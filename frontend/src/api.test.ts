import { afterEach, expect, it, vi } from "vitest";
import { api, ApiError, request, type CaptureRegression } from "./api";
afterEach(() => vi.unstubAllGlobals());
const key = {
  status: "answered" as const,
  answer: "Monday",
  missing_information: null,
  author: "human",
  source: "record",
};
function validCase() {
  return {
    task_id: "delivery",
    question: "When?",
    facts: [{ evidence_id: "fact", content: "Verified", kind: "fact" }],
    memories: [{ memory_id: "target", version: 1, visible: true }],
    expected_baseline: { ...key },
    expected_candidate: { ...key },
  };
}
function validRegression() {
  return {
    regression_id: "r1",
    name: "Delivery",
    source_proposal_id: "p/a",
    source_task_id: "delivery",
    reviewer: "human",
    reason: "Verified",
    created_at: "2026-01-01",
    case: validCase(),
    status: "active",
    revision: 1,
    case_hash: "case-1",
    lifecycle_hash: "life-1",
    confirmed_principal: "admin",
    memory_subjects: { target: null },
  };
}
const capture: CaptureRegression = {
  task_id: "delivery",
  name: "Delivery",
  reviewer: "human",
  reason: "Verified",
  expected: key,
  confirmed: true,
};
function respond(body: unknown) {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => body });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
function validDetail() {
  const test = validRegression();
  return {
    test,
    dependencies_hash: "dependencies-1",
    current_memories: {
      target: {
        memory_id: "target",
        version: 2,
        content: "Current evidence",
        source: "record",
        memory_type: "fact",
        is_deleted: false,
      },
    },
    history: [
      {
        revision: 1,
        action: "captured",
        status: "active",
        reviewer: "human",
        reason: "Verified",
        confirmed_principal: "admin",
        created_at: "2026-01-01",
        case_hash: test.case_hash,
        lifecycle_hash: test.lifecycle_hash,
        case: validCase(),
        memory_subjects: { target: null },
        dependency_snapshots: null,
      },
    ],
  };
}
it("encodes lifecycle routes and sends explicit CAS payloads without retry", async () => {
  const fetcher = respond({ ...validDetail(), test: { ...validRegression(), regression_id: "r/1" } });
  const signal = new AbortController().signal;
  await api.regressionDetail("r/1", signal);
  expect(fetcher).toHaveBeenLastCalledWith("/api/regression-tests/r%2F1", expect.objectContaining({ signal }));
  const payload = {
    expected_revision: 1,
    expected_case_hash: "case-1",
    reviewer: "human",
    reason: "Review",
    confirmed: true as const,
  };
  await api.retireRegression("r/1", payload);
  expect(fetcher).toHaveBeenLastCalledWith(
    "/api/regression-tests/r%2F1/retire",
    expect.objectContaining({ method: "POST", body: JSON.stringify(payload) }),
  );
  const reconfirm = { ...payload, expected: key, expected_dependencies_hash: "dependencies-1" };
  await api.reconfirmRegression("r/1", reconfirm);
  expect(fetcher).toHaveBeenLastCalledWith(
    "/api/regression-tests/r%2F1/reconfirm",
    expect.objectContaining({ method: "POST", body: JSON.stringify(reconfirm) }),
  );
  expect(fetcher).toHaveBeenCalledTimes(3);
});
it("rejects malformed lifecycle metadata, history, dependencies and source identity", async () => {
  for (const body of [
    { ...validDetail(), test: { ...validRegression(), status: "unknown" } },
    { ...validDetail(), test: { ...validRegression(), revision: 0 } },
    { ...validDetail(), test: { ...validRegression(), lifecycle_hash: "" } },
    { ...validDetail(), test: { ...validRegression(), confirmed_principal: null } },
    { ...validDetail(), test: { ...validRegression(), memory_subjects: {} } },
    { ...validDetail(), test: { ...validRegression(), regression_id: "another" } },
    { ...validDetail(), test: { ...validRegression(), source_task_id: "another" } },
    { ...validDetail(), history: [] },
    { ...validDetail(), history: [{ ...validDetail().history[0], action: "edited" }] },
    { ...validDetail(), history: [{ ...validDetail().history[0], revision: 2 }] },
    {
      ...validDetail(),
      history: [{ ...validDetail().history[0], dependency_snapshots: { target: { memory_id: "wrong" } } }],
    },
    { ...validDetail(), current_memories: {} },
    {
      ...validDetail(),
      current_memories: { target: { ...validDetail().current_memories.target, memory_id: "wrong" } },
    },
    { ...validDetail(), dependencies_hash: "" },
  ]) {
    const fetcher = respond(body);
    await expect(api.regressionDetail("r1")).rejects.toBeInstanceOf(ApiError);
    expect(fetcher).toHaveBeenCalledTimes(1);
  }
});
it("accepts absent/deleted current evidence for read-only inspection", async () => {
  const value = { ...validDetail(), current_memories: { target: null } };
  respond(value);
  await expect(api.regressionDetail("r1")).resolves.toEqual(value);
});
it("validates optional lifecycle registry while allowing legacy lineage", async () => {
  const base = { proposal_id: "p1", status: "pending", snapshot: {}, report: {}, audit: [] };
  respond({
    ...base,
    snapshot: {
      regression_registry: [
        { regression_id: "r1", status: "retired", revision: 2, case_hash: "case", lifecycle_hash: "life" },
      ],
    },
  });
  await expect(api.proposal("p1")).resolves.toMatchObject({ proposal_id: "p1" });
  respond({
    ...base,
    snapshot: {
      regression_registry: [
        { regression_id: "r1", status: "retired", revision: 0, case_hash: "case", lifecycle_hash: "life" },
      ],
    },
  });
  await expect(api.proposal("p1")).rejects.toThrow("Invalid regression registry");
});
it.each([409, 500])("never retries lifecycle write HTTP %s", async (status) => {
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status, json: async () => ({ detail: "Not confirmed" }) });
  vi.stubGlobal("fetch", fetcher);
  await expect(
    api.retireRegression("r1", {
      expected_revision: 1,
      expected_case_hash: "case",
      reviewer: "human",
      reason: "Review",
      confirmed: true,
    }),
  ).rejects.toMatchObject({ status });
  expect(fetcher).toHaveBeenCalledTimes(1);
});
it("encodes regression listing query and capture route and sends only the explicit human key", async () => {
  const fetcher = respond([validRegression()]);
  const signal = new AbortController().signal;
  await expect(api.regressions("memory/a & b", { signal, limit: 100 })).resolves.toHaveLength(1);
  expect(fetcher).toHaveBeenCalledWith(
    "/api/regression-tests?memory_id=memory%2Fa+%26+b&limit=100",
    expect.objectContaining({ signal }),
  );
  fetcher.mockResolvedValue({ ok: true, json: async () => validRegression() });
  await expect(api.captureRegression("p/a", capture)).resolves.toMatchObject({ regression_id: "r1" });
  expect(fetcher).toHaveBeenLastCalledWith(
    "/api/memory-proposals/p%2Fa/regressions",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify(capture),
      headers: { Accept: "application/json", "Content-Type": "application/json" },
    }),
  );
});
it.each([
  null,
  {},
  { ...validRegression(), regression_id: 7 },
  { ...validRegression(), source_task_id: "" },
  { ...validRegression(), case: null },
  { ...validRegression(), case: { ...validCase(), memories: [] } },
  { ...validRegression(), case: { ...validCase(), expected_baseline: null } },
  { ...validRegression(), case: { ...validCase(), expected_candidate: { ...key, status: "unknown" } } },
  { ...validRegression(), case: { ...validCase(), expected_candidate: { ...key, missing_information: ["missing"] } } },
  {
    ...validRegression(),
    case: { ...validCase(), expected_candidate: { ...key, status: "needs_information", answer: "AI guess" } },
  },
  { ...validRegression(), case: { ...validCase(), expected_candidate: { ...key, source: "" } } },
])("rejects malformed regression entries before display (%j)", async (entry) => {
  const fetcher = respond([entry]);
  await expect(api.regressions("target")).rejects.toBeInstanceOf(ApiError);
  expect(fetcher).toHaveBeenCalledTimes(1);
  fetcher.mockResolvedValue({ ok: true, json: async () => entry });
  await expect(api.captureRegression("p/a", capture)).rejects.toBeInstanceOf(ApiError);
  expect(fetcher).toHaveBeenCalledTimes(2);
});
it("accepts explicit needs-information preservation keys", async () => {
  const expected = {
    status: "needs_information",
    answer: null,
    missing_information: ["delivery date"],
    author: "human",
    source: "record",
  };
  const value = {
    ...validRegression(),
    case: { ...validCase(), expected_baseline: expected, expected_candidate: expected },
  };
  respond([value]);
  await expect(api.regressions("target")).resolves.toEqual([value]);
});
it.each(["source_proposal_id", "source_task_id"] as const)(
  "rejects a capture response with wrong %s without retry",
  async (field) => {
    const fetcher = respond({
      ...validRegression(),
      [field]: "other",
      case: { ...validCase(), task_id: field === "source_task_id" ? "other" : "delivery" },
    });
    await expect(api.captureRegression("p/a", capture)).rejects.toThrow("another source");
    expect(fetcher).toHaveBeenCalledTimes(1);
  },
);
it.each([409, 403, 500])("surfaces capture HTTP %s and never retries", async (status) => {
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status, json: async () => ({ detail: "Capture refused" }) });
  vi.stubGlobal("fetch", fetcher);
  await expect(api.captureRegression("p/a", capture)).rejects.toMatchObject({ status, message: "Capture refused" });
  expect(fetcher).toHaveBeenCalledTimes(1);
});
it("does not retry capture transport failures", async () => {
  const fetcher = vi.fn().mockRejectedValue(new Error("Connection lost"));
  vi.stubGlobal("fetch", fetcher);
  await expect(api.captureRegression("p/a", capture)).rejects.toThrow("Connection lost");
  expect(fetcher).toHaveBeenCalledTimes(1);
});
it.each(
  [
    null,
    {},
    [null],
    [{ ...validCase(), task_id: 9 }],
    [{ ...validCase(), question: null }],
    [{ ...validCase(), memories: null }],
    [{ ...validCase(), memories: [null] }],
    [{ ...validCase(), memories: [{ memory_id: "target", version: "1", visible: true }] }],
    [{ ...validCase(), memories: [{ memory_id: "target", version: 0, visible: true }] }],
    [{ ...validCase(), memories: [{ memory_id: "target", version: 1, visible: "yes" }] }],
    [{ ...validCase(), facts: {} }],
    [{ ...validCase(), facts: [null] }],
    [{ ...validCase(), facts: [{ evidence_id: "fact", content: {} }] }],
    [{ ...validCase(), expected_baseline: { ...key, missing_information: [null] } }],
  ].map((cases) => ({ cases })),
)("rejects malformed frozen proposal cases (%j)", async ({ cases }) => {
  const fetcher = respond({
    proposal_id: "p1",
    status: "pending",
    snapshot: { input: { cases } },
    report: {},
    audit: [],
  });
  await expect(api.proposal("p1")).rejects.toBeInstanceOf(ApiError);
  expect(fetcher).toHaveBeenCalledTimes(1);
});
it.each(
  [
    null,
    {},
    [null],
    [{ regression_id: "r1", task_id: "regression:r1" }],
    [{ regression_id: "r1", task_id: 7, case_hash: "hash" }],
  ].map((regressions) => ({ regressions })),
)("rejects malformed frozen regression lineage (%j)", async ({ regressions }) => {
  respond({ proposal_id: "p1", status: "pending", snapshot: { regressions }, report: {}, audit: [] });
  await expect(api.proposal("p1")).rejects.toBeInstanceOf(ApiError);
});
it.each(
  [null, [], "checker", { delivery: "checker" }, { delivery: [null] }, { delivery: [""] }].map((checkers) => ({
    checkers,
  })),
)("rejects malformed frozen checkers (%j)", async ({ checkers }) => {
  respond({ proposal_id: "p1", status: "pending", snapshot: { checkers }, report: {}, audit: [] });
  await expect(api.proposal("p1")).rejects.toBeInstanceOf(ApiError);
});
it("keeps legacy previews without optional cases and regression lineage readable", async () => {
  const legacy = { proposal_id: "p1", status: "pending", snapshot: {}, report: {}, audit: [] };
  const fetcher = respond(legacy);
  await expect(api.proposal("p1")).resolves.toEqual(legacy);
  const complete = {
    ...legacy,
    snapshot: {
      input: { cases: [validCase()] },
      regressions: [{ regression_id: "r1", task_id: "regression:r1", case_hash: "hash" }],
    },
  };
  fetcher.mockResolvedValue({ ok: true, json: async () => complete });
  await expect(api.proposal("p1")).resolves.toEqual(complete);
});
it("rejects malformed lists rather than rendering misleading empty data", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) }));
  await expect(api.memories()).rejects.toThrow("Invalid memory list");
  await expect(api.regressions("target")).rejects.toThrow("Invalid regression test list");
  await expect(api.proposals("", 0)).rejects.toThrow("Invalid proposal list");
});
it("refuses advice for another proposal or any authorization claim", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        proposal_id: "wrong",
        report_hash: "hash",
        laya: {},
        authorizes_application: true,
      }),
    }),
  );
  await expect(api.advisory("p1")).rejects.toThrow("Invalid advisory response");
});
it("encodes path IDs and only uses reviewed action routes", async () => {
  const fetcher = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      proposal_id: "a/b",
      status: "approved",
      snapshot: {},
      report: {},
      audit: [],
    }),
  });
  vi.stubGlobal("fetch", fetcher);
  await api.decide("a/b", "approve", "human", "reviewed", "correctness");
  expect(fetcher).toHaveBeenCalledWith(
    "/api/memory-proposals/a%2Fb/approve",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({
        reviewer: "human",
        reason: "reviewed",
        feedback_category: "correctness",
      }),
    }),
  );
});
it("reports validation detail and does not retry a failed write", async () => {
  const fetcher = vi.fn().mockResolvedValue({
    ok: false,
    status: 409,
    json: async () => ({ detail: "Stale version" }),
  });
  vi.stubGlobal("fetch", fetcher);
  await expect(api.decide("p1", "approve", "human", "reviewed", "")).rejects.toThrow("Stale version");
  expect(fetcher).toHaveBeenCalledTimes(1);
});
it("refuses malformed JSON and proposal contracts", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => {
        throw new Error("Bad JSON");
      },
    }),
  );
  await expect(request("/memories")).rejects.toThrow("invalid JSON");
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "pending" }),
    }),
  );
  await expect(api.proposal("p1")).rejects.toThrow("Invalid proposal response");
});
