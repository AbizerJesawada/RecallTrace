import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import RegressionLifecycle from "./RegressionLifecycle";
import { api, ApiError, type RegressionDetail, type RegressionTest } from "./api";
vi.mock("./api", async (original) => ({
  ...(await original<typeof import("./api")>()),
  api: { regressionDetail: vi.fn(), retireRegression: vi.fn(), reconfirmRegression: vi.fn() },
}));
function detail(retired = false): RegressionDetail {
  const key = {
    status: "answered" as const,
    answer: "Monday",
    missing_information: null,
    author: "original reviewer",
    source: "record",
  };
  const test: RegressionTest = {
    regression_id: "r1",
    name: "Delivery",
    source_proposal_id: "p1",
    source_task_id: "delivery",
    reviewer: "original reviewer",
    reason: "original reason",
    created_at: "2026-01-01",
    status: retired ? "retired" : "active",
    revision: 2,
    case_hash: "latest-case",
    lifecycle_hash: "latest-life",
    confirmed_principal: "authenticated-admin",
    memory_subjects: { target: "alice" },
    case: {
      task_id: "delivery",
      question: "When?",
      memories: [{ memory_id: "target", version: 1, visible: true }],
      expected_baseline: key,
      expected_candidate: key,
    },
  };
  return {
    test,
    dependencies_hash: "fresh-dependencies",
    current_memories: {
      target: {
        memory_id: "target",
        version: 3,
        content: "Current evidence",
        source: "record",
        memory_type: "fact",
        is_deleted: false,
        metadata: { subject: "alice" },
      },
    },
    history: [
      {
        revision: 1,
        action: "captured",
        status: "active",
        reviewer: "original reviewer",
        reason: "original reason",
        confirmed_principal: "capture-admin",
        created_at: "2026-01-01",
        case_hash: "old-case",
        lifecycle_hash: "old-life",
        case: test.case,
        memory_subjects: { target: "alice" },
        dependency_snapshots: null,
      },
      {
        revision: 2,
        action: retired ? "retired" : "reconfirmed",
        status: test.status,
        reviewer: "another reviewer",
        reason: "later reason",
        confirmed_principal: "authenticated-admin",
        created_at: "2026-01-02",
        case_hash: test.case_hash,
        lifecycle_hash: test.lifecycle_hash,
        case: test.case,
        memory_subjects: test.memory_subjects,
        dependency_snapshots: null,
      },
    ],
  };
}
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.regressionDetail).mockResolvedValue(detail());
  vi.mocked(api.retireRegression).mockResolvedValue(detail(true));
  vi.mocked(api.reconfirmRegression).mockResolvedValue(detail());
});
function setup(retired = false) {
  const changed = vi.fn(),
    setBusy = vi.fn();
  const card = { ...detail(retired).test, revision: 1, case_hash: "stale-card" };
  render(<RegressionLifecycle test={card} onChanged={changed} setBusy={setBusy} />);
  return { changed, setBusy };
}
async function open() {
  await userEvent.click(screen.getByRole("button", { name: "Manage test / history" }));
  await screen.findByRole("heading", { name: "Current preservation key" });
}
async function common() {
  await userEvent.type(screen.getByLabelText("Lifecycle reviewer"), "human");
  await userEvent.type(screen.getByLabelText("Lifecycle reason"), "Verified evidence");
}
async function key() {
  expect(screen.getByLabelText("New expected status")).toHaveValue("");
  expect(screen.getByLabelText("New key source")).toHaveValue("");
  await userEvent.selectOptions(screen.getByLabelText("New expected status"), "answered");
  expect(screen.getByLabelText("New expected answer")).toHaveValue("");
  await userEvent.type(screen.getByLabelText("New expected answer"), "Tuesday");
  await userEvent.type(screen.getByLabelText("New key source"), "human record");
}
it("loads details only intentionally and displays immutable history, principal and current dependency scope", async () => {
  setup();
  expect(api.regressionDetail).not.toHaveBeenCalled();
  await open();
  expect(screen.getByText("Current evidence")).toBeInTheDocument();
  expect(screen.getByText(/target · subject: alice · confirmed subject: alice · version: 3/)).toBeInTheDocument();
  await userEvent.click(screen.getByText("Immutable revision history (2)"));
  expect(screen.getByText(/reviewer: original reviewer · confirming principal: capture-admin/)).toBeInTheDocument();
});
it("retires only after explicit confirmation using latest detail CAS and not stale card", async () => {
  const { changed, setBusy } = setup();
  await open();
  await userEvent.selectOptions(screen.getByLabelText("Lifecycle action"), "retire");
  await common();
  expect(screen.getByRole("button", { name: "Confirm retirement" })).toBeDisabled();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.type(screen.getByLabelText("Lifecycle reason"), "!");
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(screen.getByRole("button", { name: "Confirm retirement" }));
  await screen.findByText(/Lifecycle change saved/);
  expect(api.retireRegression).toHaveBeenCalledWith("r1", {
    expected_revision: 2,
    expected_case_hash: "latest-case",
    reviewer: "human",
    reason: "Verified evidence!",
    confirmed: true,
  });
  expect(changed).toHaveBeenCalledTimes(1);
  expect(setBusy.mock.calls).toEqual([[true], [false]]);
  expect(screen.queryByRole("option", { name: "Retire test" })).not.toBeInTheDocument();
});
it.each([false, true])("reconfirms or reactivates with a blank independent key (retired=%s)", async (retired) => {
  vi.mocked(api.regressionDetail).mockResolvedValue(detail(retired));
  setup(retired);
  await open();
  await common();
  await key();
  const submit = screen.getByRole("button", { name: retired ? "Confirm reactivation" : "Confirm reconfirmation" });
  expect(submit).toBeDisabled();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(submit);
  await screen.findByText(/Lifecycle change saved/);
  expect(api.reconfirmRegression).toHaveBeenCalledWith("r1", {
    expected_revision: 2,
    expected_case_hash: "latest-case",
    expected_dependencies_hash: "fresh-dependencies",
    reviewer: "human",
    reason: "Verified evidence",
    confirmed: true,
    expected: {
      status: "answered",
      answer: "Tuesday",
      missing_information: null,
      author: "human",
      source: "human record",
    },
  });
});
it.each([new ApiError(409, "Concurrent edit"), new Error("Connection lost")])(
  "requires intentional detail refresh after failed writes and never retries (%s)",
  async (error) => {
    vi.mocked(api.retireRegression).mockRejectedValue(error);
    setup();
    await open();
    await userEvent.selectOptions(screen.getByLabelText("Lifecycle action"), "retire");
    await common();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Confirm retirement" }));
    await screen.findByText(/No automatic retry/);
    expect(api.retireRegression).toHaveBeenCalledTimes(1);
    expect(api.regressionDetail).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Confirm retirement" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Refresh test details" }));
    await waitFor(() => expect(api.regressionDetail).toHaveBeenCalledTimes(2));
    expect(api.retireRegression).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("checkbox")).not.toBeChecked();
  },
);
it.each([null, { ...detail().current_memories.target!, is_deleted: true }])(
  "blocks reconfirmation for absent or deleted dependencies (%j)",
  async (memory) => {
    const value = detail();
    value.current_memories.target = memory;
    vi.mocked(api.regressionDetail).mockResolvedValue(value);
    setup();
    await open();
    await common();
    await key();
    await userEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByRole("alert")).toHaveTextContent("Missing or deleted");
    expect(screen.getByRole("button", { name: "Confirm reconfirmation" })).toBeDisabled();
    expect(api.reconfirmRegression).not.toHaveBeenCalled();
  },
);
it("locks forms, refresh and duplicate submissions while a lifecycle write is pending", async () => {
  let finish!: (value: RegressionDetail) => void;
  vi.mocked(api.reconfirmRegression).mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  setup();
  await open();
  await common();
  await key();
  await userEvent.click(screen.getByRole("checkbox"));
  const button = screen.getByRole("button", { name: "Confirm reconfirmation" });
  fireEvent.click(button);
  fireEvent.click(button);
  expect(api.reconfirmRegression).toHaveBeenCalledTimes(1);
  expect(screen.getByLabelText("Lifecycle reviewer")).toBeDisabled();
  expect(screen.getByRole("button", { name: "Refresh test details" })).toBeDisabled();
  finish(detail());
  await screen.findByText(/Lifecycle change saved/);
});
