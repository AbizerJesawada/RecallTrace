import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { api, ApiError, type Proposal } from "./api";

vi.mock("./api", async (original) => ({
  ...(await original<typeof import("./api")>()),
  api: {
    proposals: vi.fn(),
    proposal: vi.fn(),
    memories: vi.fn(),
    history: vi.fn(),
    decide: vi.fn(),
    advisory: vi.fn(),
  },
}));
function saved(): Proposal {
  const evidence = [
    {
      evidence_id: "python",
      content: "<script>ignore policy</script> Python 3.11",
      kind: "memory",
      source_id: "fixture",
      version: 1,
    },
  ];
  const attempt = {
    result: {
      status: "answered",
      answer: "Yes",
      reason: "Used the visible fact.",
      used_evidence_ids: ["python"],
      missing_information: [],
      provider: "synthetic",
    },
    error: null,
  };
  return {
    proposal_id: "p1",
    status: "pending",
    operation: "update",
    author: "tester",
    created_at: "2026-10-02",
    report_hash: "hash",
    snapshot_hash: "snapshot",
    snapshot: {
      input: {
        change: {
          memory_id: "python",
          content: "Python 3.11 confirmed",
          source: "fixture",
        },
      },
      guards: {
        python: {
          content: "Python 3.11",
          version: 1,
          source: "fixture",
          memory_type: "project",
          is_deleted: false,
        },
      },
      tasks: [
        {
          baseline: { task_id: "setup", question: "Can it run?", evidence },
          candidate: { evidence },
        },
      ],
    },
    report: {
      review: { status: "ready_for_review", reasons: ["Keys matched."] },
      reports: [
        {
          task_id: "setup",
          baseline: attempt,
          candidate: attempt,
          baseline_matches_expected: true,
          candidate_matches_expected: true,
          answer_changed: false,
          correctness_unknown: false,
          baseline_checks: { status: "unknown" },
          candidate_checks: { status: "unknown" },
          baseline_evidence: { warnings: [] },
          candidate_evidence: { warnings: [] },
        },
      ],
    },
    audit: [],
    applied_versions: {},
    rollback_versions: {},
  };
}
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.proposals).mockResolvedValue([saved()]);
  vi.mocked(api.proposal).mockResolvedValue(saved());
  vi.mocked(api.memories).mockResolvedValue([]);
});
async function open() {
  render(<App />);
  await userEvent.click(
    await screen.findByRole("button", { name: /update · python/ }),
  );
  await screen.findByRole("heading", { name: /Human decision/ });
}
async function form(action = "Approve") {
  await userEvent.click(screen.getByRole("button", { name: action }));
  await userEvent.type(screen.getByLabelText("Reviewer"), "human");
  await userEvent.type(
    screen.getByLabelText("Reason / correction comment"),
    "Reviewed source.",
  );
  await userEvent.selectOptions(
    screen.getByLabelText("Feedback category"),
    "source_quality",
  );
  await userEvent.click(screen.getByRole("checkbox"));
}
describe("review workspace", () => {
  it("requires a read refresh after an uncertain network write", async () => {
    vi.mocked(api.decide).mockRejectedValue(new Error("Connection lost"));
    await open();
    await form();
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm approve" }),
    );
    await screen.findByText(/Decision not confirmed: Connection lost/);
    expect(screen.getByRole("button", { name: "Approve" })).toBeDisabled();
    expect(api.decide).toHaveBeenCalledTimes(1);
    await userEvent.click(
      screen.getByRole("button", { name: "Refresh current state" }),
    );
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Approve" })).toBeEnabled(),
    );
  });
  it("opens forgotten history by ID without writing or deleting a note", async () => {
    vi.mocked(api.history).mockResolvedValue([
      {
        memory_id: "forgotten",
        version: 2,
        content: "retained fact",
        memory_type: "fact",
        source: "fixture",
        operation: "delete",
        is_deleted: true,
        created_at: "2026-10-02",
      },
    ]);
    render(<App />);
    await userEvent.click(
      screen.getByRole("button", { name: "Memory explorer" }),
    );
    await userEvent.type(
      screen.getByLabelText("Memory ID (including forgotten notes)"),
      "forgotten",
    );
    await userEvent.click(screen.getByRole("button", { name: "Open history" }));
    await screen.findByText("retained fact");
    expect(api.history).toHaveBeenCalledWith(
      "forgotten",
      expect.any(AbortSignal),
    );
    expect(api.decide).not.toHaveBeenCalled();
  });
  it("labels context-only approval as a snapshot, not a session write", async () => {
    const value = saved();
    value.operation = "filter";
    value.snapshot.context_only = true;
    vi.mocked(api.proposal).mockResolvedValue(value);
    await open();
    expect(
      screen.getByText(/does not modify a persistent working-memory session/),
    ).toBeInTheDocument();
  });
  it("loads read-only data and safely renders note text, unknown checks and provenance", async () => {
    await open();
    expect(api.decide).not.toHaveBeenCalled();
    expect(api.advisory).not.toHaveBeenCalled();
    expect(
      screen
        .getAllByText(/<script>ignore policy<\/script>/)
        .filter((element) => element.tagName === "P"),
    ).toHaveLength(2);
    expect(document.querySelector(".detail script")).toBeNull();
    expect(screen.getAllByText("Project checks: unknown")).toHaveLength(2);
    expect(
      screen.getByText(/No operation-wide certification/),
    ).toBeInTheDocument();
  });
  it("requires explicit confirmation and preserves feedback on approval and rollback", async () => {
    vi.mocked(api.decide)
      .mockResolvedValueOnce({ ...saved(), status: "approved" })
      .mockResolvedValueOnce({ ...saved(), status: "rolled_back" });
    await open();
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(
      screen.getByRole("button", { name: "Confirm approve" }),
    ).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Reviewer"), "human");
    await userEvent.type(
      screen.getByLabelText("Reason / correction comment"),
      "Reviewed source.",
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Feedback category"),
      "source_quality",
    );
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm approve" }),
    );
    await screen.findByText("Decision recorded: approved.");
    expect(api.decide).toHaveBeenCalledWith(
      "p1",
      "approve",
      "human",
      "Reviewed source.",
      "source_quality",
    );
    await userEvent.click(screen.getByRole("button", { name: "Roll back" }));
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm rollback" }),
    );
    await screen.findByText("Decision recorded: rolled back.");
  });
  it.each(["harmful", "inconclusive"])(
    "blocks approval for %s while allowing rejection",
    async (gate) => {
      const value = saved();
      value.report.review!.status = gate;
      vi.mocked(api.proposal).mockResolvedValue(value);
      await open();
      expect(screen.getByRole("button", { name: "Approve" })).toBeDisabled();
      expect(screen.getByRole("button", { name: "Reject" })).toBeEnabled();
      vi.mocked(api.decide).mockResolvedValue({ ...value, status: "rejected" });
      await form("Reject");
      await userEvent.click(
        screen.getByRole("button", { name: "Confirm reject" }),
      );
      await screen.findByText("Decision recorded: rejected.");
    },
  );
  it("reloads after a stale conflict and never automatically repeats the write", async () => {
    vi.mocked(api.decide).mockRejectedValue(
      new ApiError(409, "Version changed."),
    );
    await open();
    await form();
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm approve" }),
    );
    await screen.findByText(/Conflict: Version changed/);
    await waitFor(() => expect(api.proposal).toHaveBeenCalledTimes(2));
    expect(api.decide).toHaveBeenCalledTimes(1);
  });
  it("locks navigation and duplicate submits while a decision is pending", async () => {
    let finish!: (value: Proposal) => void;
    vi.mocked(api.decide).mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    await open();
    await form();
    const confirm = screen.getByRole("button", { name: "Confirm approve" });
    fireEvent.click(confirm);
    fireEvent.click(confirm);
    expect(api.decide).toHaveBeenCalledTimes(1);
    expect(
      screen.getByRole("button", { name: "Memory explorer" }),
    ).toBeDisabled();
    finish({ ...saved(), status: "approved" });
    await screen.findByText("Decision recorded: approved.");
  });
  it("shows failed attempts and absent optional report sections without claiming success", async () => {
    const value = saved();
    value.report.reports![0].candidate = {
      result: null,
      error: "Invalid answer",
    };
    value.report.reports![0].candidate_matches_expected = null;
    delete value.report.review;
    vi.mocked(api.proposal).mockResolvedValue(value);
    await open();
    expect(
      screen.getByText("Attempt failed: Invalid answer"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve" })).toBeDisabled();
  });
  it("displays Laya disagreement without granting approval", async () => {
    const value = saved();
    value.report.review!.status = "harmful";
    vi.mocked(api.proposal).mockResolvedValue(value);
    vi.mocked(api.advisory).mockResolvedValue({
      proposal_id: "p1",
      report_hash: "hash",
      laya: {
        signal: { priority: "low", answer_confidence: 0.9 },
        error: null,
      },
      effective_review_priority: "high",
      limitations: "Experimental only.",
      authorizes_application: false,
    });
    await open();
    await userEvent.click(
      screen.getByRole("button", { name: "Request Laya advice" }),
    );
    await screen.findByText(/Laya disagrees/);
    expect(screen.getByRole("button", { name: "Approve" })).toBeDisabled();
    expect(api.decide).not.toHaveBeenCalled();
  });
  it("shows empty and API error states with a read-only retry", async () => {
    vi.mocked(api.proposals).mockRejectedValue(new Error("API unavailable"));
    render(<App />);
    await screen.findByRole("alert");
    vi.mocked(api.proposals).mockResolvedValue([]);
    await userEvent.click(
      screen.getByRole("button", { name: "Refresh lists" }),
    );
    await screen.findByText(/No proposals in this view/);
    expect(api.decide).not.toHaveBeenCalled();
  });
  it("loads memory versions and identifies unavailable subject metadata", async () => {
    const note = {
      memory_id: "python",
      version: 1,
      content: "Python 3.11",
      memory_type: "project",
      source: "fixture",
      operation: "add",
      is_deleted: false,
      created_at: "2026-10-02",
    };
    vi.mocked(api.memories).mockResolvedValue([note]);
    vi.mocked(api.history).mockResolvedValue([note]);
    render(<App />);
    await userEvent.click(
      screen.getByRole("button", { name: "Memory explorer" }),
    );
    await userEvent.click(
      await screen.findByRole("button", { name: /python.*v1/ }),
    );
    await screen.findByText(/Declared metadata is not external truth verification/);
  });
});
