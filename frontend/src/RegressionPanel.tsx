import { useEffect, useMemo, useRef, useState } from "react";
import RegressionLifecycle from "./RegressionLifecycle";
import { api, ApiError, type AnswerKey, type Proposal, type RegressionTest, type Report } from "./api";

function failed(report: Report) {
  return (
    report.answer_changed === true ||
    report.candidate_matches_expected === false ||
    report.baseline_matches_expected === false ||
    report.candidate_checks?.status === "failed" ||
    report.baseline_checks?.status === "failed" ||
    report.candidate?.result === null ||
    report.baseline?.result === null
  );
}

export default function RegressionPanel({
  proposal,
  busy = false,
  setBusy = () => {},
}: {
  proposal: Proposal;
  busy?: boolean;
  setBusy?: (value: boolean) => void;
}) {
  const target = proposal.snapshot.input?.change?.memory_id;
  const summarySources = proposal.snapshot.input?.change?.summary_sources;
  const affectedIds = useMemo(() => {
    const values = [target, ...(summarySources ?? []).map((ref) => ref.memory_id)];
    return [...new Set(values.filter((value): value is string => Boolean(value)))];
  }, [target, summarySources]);
  const eligible = (proposal.snapshot.input?.cases ?? []).filter(
    (item) =>
      !item.task_id.startsWith("regression:") &&
      item.memories?.length > 0 &&
      !proposal.snapshot.checkers?.[item.task_id]?.length &&
      (proposal.report.reports ?? []).some((report) => report.task_id === item.task_id && failed(report)),
  );
  const [tests, setTests] = useState<RegressionTest[]>([]);
  const [loading, setLoading] = useState(false);
  const [listError, setListError] = useState("");
  const [truncated, setTruncated] = useState(false);
  const [revision, setRevision] = useState(0);
  const [open, setOpen] = useState(false);
  const [taskId, setTaskId] = useState("");
  const [name, setName] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [reason, setReason] = useState("");
  const [status, setStatus] = useState<AnswerKey["status"] | "">("");
  const [answer, setAnswer] = useState("");
  const [missing, setMissing] = useState("");
  const [source, setSource] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [notice, setNotice] = useState("");
  const lock = useRef(false);
  const selected = eligible.find((item) => item.task_id === taskId);
  const missingItems = missing
    .split("\n")
    .map((value) => value.trim())
    .filter(Boolean);
  const valid =
    selected &&
    name.trim() &&
    reviewer.trim() &&
    reason.trim() &&
    source.trim() &&
    (status === "answered" ? answer.trim() : status === "needs_information" && missingItems.length > 0);

  useEffect(() => {
    const controller = new AbortController();
    setListError("");
    if (!affectedIds.length) {
      setTests([]);
      setTruncated(false);
      return () => controller.abort();
    }
    setLoading(true);
    Promise.all(affectedIds.map((memoryId) => api.regressions(memoryId, { signal: controller.signal, limit: 100 })))
      .then((pages) => {
        if (controller.signal.aborted) return;
        const merged = new Map<string, RegressionTest>();
        for (const values of pages) {
          for (const value of values) merged.set(value.regression_id, value);
        }
        setTests([...merged.values()]);
        setTruncated(pages.some((values) => values.length === 100));
        setLoading(false);
        setUncertain(false);
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setListError(error instanceof Error ? error.message : String(error));
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [affectedIds, proposal.proposal_id, revision]);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!valid || !confirmed || lock.current || busy || loading || uncertain || !status || !target) return;
    lock.current = true;
    setSaving(true);
    setBusy(true);
    setNotice("Saving human-confirmed regression…");
    try {
      await api.captureRegression(proposal.proposal_id, {
        task_id: taskId,
        name: name.trim(),
        reviewer: reviewer.trim(),
        reason: reason.trim(),
        expected: {
          status,
          answer: status === "answered" ? answer.trim() : null,
          missing_information: status === "needs_information" ? missingItems : null,
          author: reviewer.trim(),
          source: source.trim(),
        },
        confirmed: true,
      });
      setOpen(false);
      setNotice(
        "Regression saved. Old previews are stale; create a new preview before approval. Reloading saved tests.",
      );
      setRevision((value) => value + 1);
    } catch (error) {
      setUncertain(true);
      const detail = error instanceof Error ? error.message : String(error);
      setNotice(
        error instanceof ApiError && error.status === 409
          ? `Duplicate or conflict (409): ${detail}. Reload saved tests and inspect before another attempt. No automatic retry.`
          : `Save not confirmed: ${detail}. Reload saved tests before deciding whether to retry. No automatic retry.`,
      );
    } finally {
      setConfirmed(false);
      lock.current = false;
      setSaving(false);
      setBusy(false);
    }
  }

  return (
    <section aria-label="Failure to regression test">
      <h3>Failure → Regression Test</h3>
      <p>
        Active saved tests are automatically reused on future affected proposals; retired tests remain in history but do
        not run. Coverage is not universal and does not certify general correctness. Adding a test makes old previews
        stale.
      </p>
      <p>
        Listing and history are read-only. Saving, retiring and reconfirming require unscoped admin access;
        subject-scoped principals cannot use these routes. Reviewer names do not grant access.
      </p>
      <p>
        Cases using custom project checkers cannot be captured until those checkers can be reproducibly replayed. Saved
        revisions are immutable. Retire protection or reconfirm an independent key through audited lifecycle revisions;
        verify each key carefully.
      </p>
      <h4>Regressions in this frozen preview</h4>
      {proposal.snapshot.regressions?.length ? (
        <ul>
          {proposal.snapshot.regressions.map((item) => (
            <li key={item.regression_id}>
              {item.regression_id} · task: {item.task_id} · case hash: {item.case_hash}. Results appear in Task
              comparisons above.
            </li>
          ))}
        </ul>
      ) : (
        <p>No regression lineage recorded in this preview.</p>
      )}
      <h4>Saved tests for {affectedIds.length ? affectedIds.join(", ") : "unknown target"} (up to 100 per memory)</h4>
      {!affectedIds.length ? (
        <p>Target memory not recorded; listing unavailable.</p>
      ) : (
        <>
          <button type="button" disabled={busy || saving || loading} onClick={() => setRevision((value) => value + 1)}>
            Reload saved tests
          </button>
          {loading && <p role="status">Loading regression tests…</p>}
          {truncated && (
            <p role="status">
              Showing the first 100 tests for at least one referenced memory; additional matches may exist.
            </p>
          )}
          {listError ? (
            <p role="alert">Could not load regression tests: {listError}</p>
          ) : tests.length ? (
            <ul>
              {tests.map((test) => (
                <li key={test.regression_id}>
                  <strong>{test.name}</strong> · {test.regression_id}
                  <p>
                    Source proposal: {test.source_proposal_id} · source task: {test.source_task_id} · reviewer:{" "}
                    {test.reviewer} · {test.created_at}
                  </p>
                  <p>{test.reason}</p>
                  <p>{test.case.question}</p>
                  <details>
                    <summary>Saved preservation key and memory references</summary>
                    <pre>{JSON.stringify(test.case, null, 2)}</pre>
                  </details>
                  <RegressionLifecycle
                    test={test}
                    busy={busy || saving}
                    setBusy={setBusy}
                    onChanged={() => {
                      setNotice(
                        "Regression lifecycle changed. Old previews are stale; create a new preview before approval. Reloading saved tests.",
                      );
                      setRevision((value) => value + 1);
                    }}
                  />
                </li>
              ))}
            </ul>
          ) : (
            !loading && <p>No saved regression tests for this target.</p>
          )}
        </>
      )}
      {!open ? (
        <button
          type="button"
          disabled={busy || !target || !eligible.length}
          onClick={() => {
            setOpen(true);
            setConfirmed(false);
          }}
        >
          Capture regression test
        </button>
      ) : (
        <form
          onSubmit={save}
          onChange={(event) => {
            if (!(event.target instanceof HTMLInputElement) || event.target.type !== "checkbox") setConfirmed(false);
          }}
        >
          <p>
            Enter an independent human-confirmed preservation answer, the SAME expected answer for baseline and
            candidate. Observed AI answers are not a trusted key and are not prefilled.
          </p>
          <fieldset disabled={busy || saving}>
            <legend>Human-confirmed regression</legend>
            <label>
              Source task ID
              <select required value={taskId} onChange={(event) => setTaskId(event.target.value)}>
                <option value="">Choose a failing source task</option>
                {eligible.map((item) => (
                  <option key={item.task_id} value={item.task_id}>
                    {item.task_id}
                  </option>
                ))}
              </select>
            </label>
            {selected && (
              <div>
                <h4>Source question</h4>
                <p>{selected.question}</p>
                <h4>Frozen supporting evidence references</h4>
                <ul>
                  {selected.memories.map((ref, index) => (
                    <li key={`${ref.memory_id}-${index}`}>
                      {ref.memory_id} · version: {ref.version} · evidence: {ref.evidence_id ?? ref.memory_id} · subject:{" "}
                      {ref.subject ?? "not recorded"} · visible: {String(ref.visible)}
                      <p>{proposal.snapshot.guards?.[ref.memory_id]?.content ?? "Guard content not recorded"}</p>
                    </li>
                  ))}
                </ul>
                {selected.facts?.map((fact) => (
                  <p key={fact.evidence_id}>
                    {fact.evidence_id} (caller-supplied {fact.kind ?? "fact"}): {fact.content}
                  </p>
                ))}
              </div>
            )}
            <label>
              Test name
              <input required maxLength={100} value={name} onChange={(event) => setName(event.target.value)} />
            </label>
            <label>
              Regression reviewer
              <input required maxLength={100} value={reviewer} onChange={(event) => setReviewer(event.target.value)} />
            </label>
            <label>
              Regression reason
              <textarea required maxLength={1000} value={reason} onChange={(event) => setReason(event.target.value)} />
            </label>
            <label>
              Expected status
              <select required value={status} onChange={(event) => setStatus(event.target.value as typeof status)}>
                <option value="">Choose expected status</option>
                <option value="answered">Answered</option>
                <option value="needs_information">Needs information</option>
              </select>
            </label>
            {status === "answered" && (
              <label>
                Expected preservation answer
                <textarea
                  required
                  maxLength={20000}
                  value={answer}
                  onChange={(event) => setAnswer(event.target.value)}
                />
              </label>
            )}
            {status === "needs_information" && (
              <label>
                Expected missing information (one item per line)
                <textarea required value={missing} onChange={(event) => setMissing(event.target.value)} />
              </label>
            )}
            <label>
              Expected key source
              <input required maxLength={255} value={source} onChange={(event) => setSource(event.target.value)} />
            </label>
            <label className="check">
              <input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />I
              independently confirm this same preservation key for baseline and candidate.
            </label>
            <button disabled={!valid || !confirmed || uncertain || loading}>Save regression test</button>
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                setConfirmed(false);
              }}
            >
              Cancel capture
            </button>
          </fieldset>
        </form>
      )}
      {!eligible.length && (
        <p>
          No capturable failures with stored memory references. Passing tasks, custom-check cases, and generated
          regression tasks cannot be captured.
        </p>
      )}
      {notice && <p role="status">{notice}</p>}
    </section>
  );
}
