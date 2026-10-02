import { afterEach, expect, it, vi } from "vitest";
import { api, request } from "./api";
afterEach(() => vi.unstubAllGlobals());
it("rejects malformed lists rather than rendering misleading empty data", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) }),
  );
  await expect(api.memories()).rejects.toThrow("Invalid memory list");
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
  await expect(
    api.decide("p1", "approve", "human", "reviewed", ""),
  ).rejects.toThrow("Stale version");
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
