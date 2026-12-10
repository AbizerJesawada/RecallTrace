import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RegressionPanel from "./RegressionPanel";
import { api, ApiError, type Proposal, type RegressionTest } from "./api";

vi.mock("./api", async (original) => ({
  ...(await original<typeof import("./api")>()),
  api: { regressions: vi.fn(), captureRegression: vi.fn() },
}));
function fixture(): Proposal {
  const attempt = {
    result: {
      status: "answered",
      answer: "AI guess",
      reason: "guess",
      used_evidence_ids: [],
      missing_information: [],
      provider: "fixture",
    },
    error: null,
  };
  return {
    proposal_id: "proposal-1",
    status: "pending",
    operation: "update",
    author: "fixture",
    created_at: "2026-01-01",
    snapshot_hash: "snapshot",
    report_hash: "report",
    applied_versions: {},
    rollback_versions: {},
    audit: [],
    snapshot: {
      input: {
        change: { memory_id: "target" },
        cases: [
          {
            task_id: "delivery",
            question: "When is delivery?",
            facts: [],
            memories: [{ memory_id: "target", version: 2, evidence_id: "delivery-evidence", visible: true }],
          },
        ],
      },
      guards: {
        target: {
          version: 2,
          content: "Delivery Monday",
          source: "human record",
          memory_type: "fact",
          is_deleted: false,
        },
      },
      regressions: [{ regression_id: "prior", task_id: "regression:prior", case_hash: "frozen-hash" }],
    },
    report: {
      reports: [
        {
          task_id: "delivery",
          baseline: attempt,
          candidate: attempt,
          answer_changed: true,
          baseline_matches_expected: null,
          candidate_matches_expected: null,
          correctness_unknown: true,
          baseline_checks: { status: "unknown" },
          candidate_checks: { status: "unknown" },
          baseline_evidence: { warnings: [] },
          candidate_evidence: { warnings: [] },
        },
      ],
    },
  };
}
function stored(): RegressionTest {
  return {
    regression_id: "r1",
    name: "Preserve delivery",
    source_proposal_id: "proposal-1",
    source_task_id: "delivery",
    reviewer: "human",
    reason: "Verified original record",
    created_at: "2026-01-02",
    status: "active",
    revision: 1,
    case_hash: "case-1",
    lifecycle_hash: "life-1",
    confirmed_principal: "admin",
    memory_subjects: { target: null },
    case: {
      ...fixture().snapshot.input!.cases![0],
      expected_baseline: {
        status: "answered",
        answer: "Monday",
        missing_information: null,
        author: "human",
        source: "record",
      },
      expected_candidate: {
        status: "answered",
        answer: "Monday",
        missing_information: null,
        author: "human",
        source: "record",
      },
    },
  };
}
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.regressions).mockResolvedValue([]);
  vi.mocked(api.captureRegression).mockResolvedValue(stored());
});
async function openForm() {
  await screen.findByText("No saved regression tests for this target.");
  await userEvent.click(screen.getByRole("button", { name: "Capture regression test" }));
  await userEvent.selectOptions(screen.getByLabelText("Source task ID"), "delivery");
  await userEvent.type(screen.getByLabelText("Test name"), "Preserve delivery");
  await userEvent.type(screen.getByLabelText("Regression reviewer"), "human");
  await userEvent.type(screen.getByLabelText("Regression reason"), "Verified original record");
  await userEvent.type(screen.getByLabelText("Expected key source"), "record");
}
async function answeredForm() {
  await openForm();
  await userEvent.selectOptions(screen.getByLabelText("Expected status"), "answered");
  expect(screen.getByLabelText("Expected preservation answer")).toHaveValue("");
  await userEvent.type(screen.getByLabelText("Expected preservation answer"), "Monday");
}
describe("failure to regression", () => {
  it("requires independent human confirmation, submits the human key and source lineage, then reloads", async () => {
    render(<RegressionPanel proposal={fixture()} />);
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    await answeredForm();
    expect(screen.getByText("When is delivery?")).toBeInTheDocument();
    expect(screen.getByText(/target · version: 2 · evidence: delivery-evidence/)).toBeInTheDocument();
    expect(screen.getByText(/frozen-hash/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save regression test" })).toBeDisabled();
    expect(api.captureRegression).not.toHaveBeenCalled();
    vi.mocked(api.regressions).mockResolvedValue([stored()]);
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Save regression test" }));
    await screen.findByText(/Regression saved/);
    expect(api.captureRegression).toHaveBeenCalledWith("proposal-1", {
      task_id: "delivery",
      name: "Preserve delivery",
      reviewer: "human",
      reason: "Verified original record",
      confirmed: true,
      expected: { status: "answered", answer: "Monday", missing_information: null, author: "human", source: "record" },
    });
    await screen.findByText("Preserve delivery");
    expect(api.regressions).toHaveBeenCalledTimes(2);
    expect(api.regressions).toHaveBeenCalledWith(
      "target",
      expect.objectContaining({
        signal: expect.any(AbortSignal),
        limit: 100,
      }),
    );
  });
  it("submits an explicit missing-information key and clears confirmation on edits", async () => {
    render(<RegressionPanel proposal={fixture()} />);
    await openForm();
    await userEvent.selectOptions(screen.getByLabelText("Expected status"), "needs_information");
    await userEvent.type(screen.getByLabelText(/Expected missing information/), "delivery date\nverified source");
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.type(screen.getByLabelText("Test name"), "!");
    expect(screen.getByRole("checkbox")).not.toBeChecked();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Save regression test" }));
    await waitFor(() => expect(api.captureRegression).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.captureRegression).mock.calls[0][1].expected).toEqual({
      status: "needs_information",
      answer: null,
      missing_information: ["delivery date", "verified source"],
      author: "human",
      source: "record",
    });
  });
  it.each([new ApiError(409, "Already captured"), new Error("Connection lost")])(
    "does not retry failed saves and offers an intentional listing reload (%s)",
    async (error) => {
      vi.mocked(api.captureRegression).mockRejectedValue(error);
      render(<RegressionPanel proposal={fixture()} />);
      await answeredForm();
      await userEvent.click(screen.getByRole("checkbox"));
      await userEvent.click(screen.getByRole("button", { name: "Save regression test" }));
      await screen.findByText(/No automatic retry/);
      expect(api.captureRegression).toHaveBeenCalledTimes(1);
      expect(api.regressions).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("button", { name: "Save regression test" })).toBeDisabled();
      await userEvent.click(screen.getByRole("button", { name: "Reload saved tests" }));
      await waitFor(() => expect(api.regressions).toHaveBeenCalledTimes(2));
      expect(api.captureRegression).toHaveBeenCalledTimes(1);
    },
  );
  it("locks duplicate submissions while the write is in flight", async () => {
    let finish!: (value: RegressionTest) => void;
    vi.mocked(api.captureRegression).mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    render(<RegressionPanel proposal={fixture()} />);
    await answeredForm();
    await userEvent.click(screen.getByRole("checkbox"));
    const submit = screen.getByRole("button", { name: "Save regression test" });
    fireEvent.click(submit);
    fireEvent.click(submit);
    expect(api.captureRegression).toHaveBeenCalledTimes(1);
    finish(stored());
    await screen.findByText(/Regression saved/);
  });
  it("shows listing errors without writes and allows read-only reload", async () => {
    vi.mocked(api.regressions).mockRejectedValueOnce(new Error("Forbidden"));
    render(<RegressionPanel proposal={fixture()} />);
    await screen.findByRole("alert");
    expect(screen.getByText(/Could not load regression tests: Forbidden/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Reload saved tests" }));
    await screen.findByText("No saved regression tests for this target.");
    expect(api.captureRegression).not.toHaveBeenCalled();
  });
  it.each([
    "baseline mismatch",
    "candidate mismatch",
    "baseline check",
    "candidate check",
    "baseline attempt",
    "candidate attempt",
  ])("captures %s even without an answer change", async (kind) => {
    const proposal = fixture();
    const report = proposal.report.reports![0];
    report.answer_changed = false;
    if (kind === "baseline mismatch") report.baseline_matches_expected = false;
    if (kind === "candidate mismatch") report.candidate_matches_expected = false;
    if (kind === "baseline check") report.baseline_checks.status = "failed";
    if (kind === "candidate check") report.candidate_checks.status = "failed";
    if (kind === "baseline attempt") report.baseline = { result: null, error: "failed" };
    if (kind === "candidate attempt") report.candidate = { result: null, error: "failed" };
    render(<RegressionPanel proposal={proposal} />);
    await screen.findByText("No saved regression tests for this target.");
    expect(screen.getByRole("button", { name: "Capture regression test" })).toBeEnabled();
  });
  it.each(["passing", "generated", "no stored references", "custom checker"])(
    "does not capture %s reports",
    async (kind) => {
      const proposal = fixture();
      if (kind === "passing") proposal.report.reports![0].answer_changed = false;
      if (kind === "generated") {
        proposal.snapshot.input!.cases![0].task_id = "regression:generated";
        proposal.report.reports![0].task_id = "regression:generated";
      }
      if (kind === "no stored references") proposal.snapshot.input!.cases![0].memories = [];
      if (kind === "custom checker") proposal.snapshot.checkers = { delivery: ["project.ClaimCheck"] };
      render(<RegressionPanel proposal={proposal} />);
      await screen.findByText("No saved regression tests for this target.");
      expect(screen.getByRole("button", { name: "Capture regression test" })).toBeDisabled();
      expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
      expect(api.captureRegression).not.toHaveBeenCalled();
    },
  );
  it("lists tests that match a summarization source as well as the primary target", async () => {
    const proposal = fixture();
    proposal.snapshot.input!.change!.summary_sources = [{ memory_id: "source", version: 1 }];
    const sourceTest: RegressionTest = {
      ...stored(),
      regression_id: "r-source",
      name: "Source preservation",
      memory_subjects: { source: null },
      case: { ...stored().case, memories: [{ memory_id: "source", version: 1, visible: true }] },
    };
    vi.mocked(api.regressions).mockImplementation(async (memoryId) => (memoryId === "source" ? [sourceTest] : []));
    render(<RegressionPanel proposal={proposal} />);
    await screen.findByText("Source preservation");
    expect(api.regressions).toHaveBeenCalledWith("target", expect.objectContaining({ limit: 100 }));
    expect(api.regressions).toHaveBeenCalledWith("source", expect.objectContaining({ limit: 100 }));
  });
  it("shows a truncation indicator when a listing reaches the page cap", async () => {
    vi.mocked(api.regressions).mockResolvedValue(
      Array.from({ length: 100 }, (_, index) => ({ ...stored(), regression_id: `r-${index}`, name: `Test ${index}` })),
    );
    render(<RegressionPanel proposal={fixture()} />);
    await screen.findByText(/Showing the first 100 tests/);
  });
});
