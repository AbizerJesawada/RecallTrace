import { useId, useRef, useState } from "react";
import { api, ApiError, type AnswerKey, type RegressionDetail, type RegressionTest } from "./api";

export default function RegressionLifecycle({
  test,
  busy = false,
  setBusy = () => {},
  onChanged,
}: {
  test: RegressionTest;
  busy?: boolean;
  setBusy?: (value: boolean) => void;
  onChanged: () => void;
}) {
  const id = useId();
  const [detail, setDetail] = useState<RegressionDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [notice, setNotice] = useState("");
  const [action, setAction] = useState<"retire" | "reconfirm">("reconfirm");
  const [reviewer, setReviewer] = useState("");
  const [reason, setReason] = useState("");
  const [status, setStatus] = useState<AnswerKey["status"] | "">("");
  const [answer, setAnswer] = useState("");
  const [missing, setMissing] = useState("");
  const [source, setSource] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const lock = useRef(false);
  const current = detail?.test ?? test;
  const unavailable =
    !detail ||
    current.case.memories.some(
      (ref) => !detail.current_memories[ref.memory_id] || detail.current_memories[ref.memory_id]?.is_deleted,
    );
  const missingItems = missing
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
  const valid =
    reviewer.trim() &&
    reason.trim() &&
    (action === "retire"
      ? current.status === "active"
      : !unavailable &&
        source.trim() &&
        (status === "answered" ? answer.trim() : status === "needs_information" && missingItems.length > 0));
  const disabled = busy || loading || saving;
  async function load() {
    if (lock.current || busy) return;
    lock.current = true;
    setLoading(true);
    setConfirmed(false);
    try {
      const value = await api.regressionDetail(test.regression_id);
      setDetail(value);
      setUncertain(false);
      setNotice("");
      if (value.test.status === "retired") setAction("reconfirm");
    } catch (error) {
      setNotice(`Could not refresh test: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      lock.current = false;
      setLoading(false);
    }
  }
  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!detail || !valid || !confirmed || disabled || uncertain || lock.current) return;
    lock.current = true;
    setSaving(true);
    setBusy(true);
    const payload = {
      expected_revision: detail.test.revision,
      expected_case_hash: detail.test.case_hash,
      reviewer: reviewer.trim(),
      reason: reason.trim(),
      confirmed: true as const,
    };
    try {
      const value =
        action === "retire"
          ? await api.retireRegression(test.regression_id, payload)
          : await api.reconfirmRegression(test.regression_id, {
              ...payload,
              expected_dependencies_hash: detail.dependencies_hash,
              expected: {
                status: status as AnswerKey["status"],
                answer: status === "answered" ? answer.trim() : null,
                missing_information: status === "needs_information" ? missingItems : null,
                author: reviewer.trim(),
                source: source.trim(),
              },
            });
      setDetail(value);
      setAction("reconfirm");
      setStatus("");
      setAnswer("");
      setMissing("");
      setSource("");
      setNotice("Lifecycle change saved. Old previews are stale; create a fresh proposal preview before approval.");
      onChanged();
    } catch (error) {
      setUncertain(true);
      setNotice(
        `${error instanceof ApiError && error.status === 409 ? "Conflict (409)" : "Write not confirmed"}: ${error instanceof Error ? error.message : String(error)}. Refresh test details intentionally before retrying. No automatic retry.`,
      );
    } finally {
      setConfirmed(false);
      lock.current = false;
      setSaving(false);
      setBusy(false);
    }
  }
  return (
    <section aria-label={`Lifecycle for ${test.name}`}>
      <p>
        Status: {current.status} · revision: {current.revision} · confirming principal: {current.confirmed_principal}
      </p>
      <button type="button" disabled={disabled} onClick={load}>
        {detail ? "Refresh test details" : "Manage test / history"}
      </button>
      {loading && <p role="status">Loading test details…</p>}
      {detail && (
        <>
          <h5>Current preservation key</h5>
          <pre>{JSON.stringify(current.case.expected_candidate, null, 2)}</pre>
          <h5>Current dependency evidence</h5>
          <ul>
            {current.case.memories.map((ref, index) => {
              const memory = detail.current_memories[ref.memory_id];
              return (
                <li key={`${ref.memory_id}-${index}`}>
                  {ref.memory_id} · subject: {memory?.metadata?.subject ?? "not recorded"} · confirmed subject:{" "}
                  {current.memory_subjects[ref.memory_id] ?? "not recorded"} · version: {memory?.version ?? "absent"}
                  <p>{!memory ? "Dependency absent" : memory.is_deleted ? "Dependency deleted" : memory.content}</p>
                  {memory && (
                    <p>
                      Source: {memory.source} · type: {memory.memory_type}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
          <details>
            <summary>Immutable revision history ({detail.history.length})</summary>
            <ol>
              {detail.history.map((entry) => (
                <li key={entry.revision}>
                  Revision {entry.revision} · {entry.action} · {entry.status} · reviewer: {entry.reviewer} · confirming
                  principal: {entry.confirmed_principal} · {entry.created_at}
                  <p>{entry.reason}</p>
                  <pre>
                    {JSON.stringify(
                      {
                        case: entry.case,
                        memory_subjects: entry.memory_subjects,
                        dependency_snapshots: entry.dependency_snapshots,
                      },
                      null,
                      2,
                    )}
                  </pre>
                </li>
              ))}
            </ol>
          </details>
          <form
            aria-label={`Lifecycle form for ${test.name}`}
            onSubmit={save}
            onChange={(event) => {
              if (!(event.target instanceof HTMLInputElement) || event.target.type !== "checkbox") setConfirmed(false);
            }}
          >
            <fieldset disabled={disabled || uncertain}>
              <legend>Review lifecycle revision</legend>
              <label htmlFor={`${id}-action`}>Lifecycle action</label>
              <select
                id={`${id}-action`}
                value={action}
                onChange={(event) => setAction(event.target.value as typeof action)}
              >
                <option value="reconfirm">
                  {current.status === "retired" ? "Reactivate with new key" : "Reconfirm with new key"}
                </option>
                {current.status === "active" && <option value="retire">Retire test</option>}
              </select>
              <p>
                {action === "retire"
                  ? "Retiring removes this protection on fresh proposals. Existing revisions remain immutable and old previews become stale."
                  : "Reconfirmation activates this test with current dependencies and an independent new key. Old previews become stale. Question, facts, references, aliases and visibility cannot be edited."}
              </p>
              <label htmlFor={`${id}-reviewer`}>Lifecycle reviewer</label>
              <input
                id={`${id}-reviewer`}
                maxLength={100}
                required
                value={reviewer}
                onChange={(event) => setReviewer(event.target.value)}
              />
              <label htmlFor={`${id}-reason`}>Lifecycle reason</label>
              <textarea
                id={`${id}-reason`}
                maxLength={1000}
                required
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
              {action === "reconfirm" && (
                <>
                  <p>Enter a new independent human key. AI answers and the saved key are not prefilled.</p>
                  {unavailable && <p role="alert">Missing or deleted current dependencies block reconfirmation.</p>}
                  <label htmlFor={`${id}-status`}>New expected status</label>
                  <select
                    id={`${id}-status`}
                    required
                    value={status}
                    onChange={(event) => setStatus(event.target.value as typeof status)}
                  >
                    <option value="">Choose expected status</option>
                    <option value="answered">Answered</option>
                    <option value="needs_information">Needs information</option>
                  </select>
                  {status === "answered" && (
                    <>
                      <label htmlFor={`${id}-answer`}>New expected answer</label>
                      <textarea
                        id={`${id}-answer`}
                        maxLength={20000}
                        required
                        value={answer}
                        onChange={(event) => setAnswer(event.target.value)}
                      />
                    </>
                  )}
                  {status === "needs_information" && (
                    <>
                      <label htmlFor={`${id}-missing`}>New missing information (one item per line)</label>
                      <textarea
                        id={`${id}-missing`}
                        required
                        value={missing}
                        onChange={(event) => setMissing(event.target.value)}
                      />
                    </>
                  )}
                  <label htmlFor={`${id}-source`}>New key source</label>
                  <input
                    id={`${id}-source`}
                    maxLength={255}
                    required
                    value={source}
                    onChange={(event) => setSource(event.target.value)}
                  />
                </>
              )}
              <label htmlFor={`${id}-confirm`}>
                <input
                  id={`${id}-confirm`}
                  type="checkbox"
                  checked={confirmed}
                  onChange={(event) => setConfirmed(event.target.checked)}
                />
                I independently confirm this lifecycle change and its effect on protection.
              </label>
              <button disabled={!valid || !confirmed}>
                {action === "retire"
                  ? "Confirm retirement"
                  : current.status === "retired"
                    ? "Confirm reactivation"
                    : "Confirm reconfirmation"}
              </button>
            </fieldset>
          </form>
        </>
      )}
      {notice && <p role="status">{notice}</p>}
    </section>
  );
}
