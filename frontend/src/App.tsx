import { useEffect, useRef, useState } from "react";
import AgentPanel from "./AgentPanel";
import {
  api,
  ApiError,
  type Action,
  type Advisory,
  type Evidence,
  type Proposal,
  type Report,
} from "./api";

function useRead<T>(
  load: (signal: AbortSignal) => Promise<T>,
  keys: unknown[],
) {
  const [state, setState] = useState<{
    data?: T;
    error?: string;
    loading: boolean;
  }>({ loading: true });
  useEffect(() => {
    const controller = new AbortController();
    setState({ loading: true });
    load(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ data, loading: false });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setState({ error: String(error.message || error), loading: false });
      });
    return () => controller.abort();
  }, keys); // Callers supply the complete stable request key; obsolete reads are cancelled.
  return state;
}
const display = (value: unknown) =>
  value === null || value === undefined
    ? "Unknown / not recorded"
    : String(value);
function Badge({ value }: { value: string }) {
  return <span className={`badge ${value}`}>{value.replaceAll("_", " ")}</span>;
}
function Json({ value, label }: { value: unknown; label: string }) {
  return (
    <details>
      <summary>{label}</summary>
      <pre>{JSON.stringify(value ?? "Not recorded", null, 2)}</pre>
    </details>
  );
}
function EvidenceList({
  items,
  used = [],
}: {
  items: Evidence[];
  used?: string[];
}) {
  return (
    <ul className="evidence">
      {items.map((item) => (
        <li key={item.evidence_id}>
          <strong>{item.evidence_id}</strong>
          {used.includes(item.evidence_id) && <Badge value="cited" />}
          <p className="content">{item.content}</p>
          <small>
            {item.kind} · subject: {display(item.subject)} · source:{" "}
            {display(item.source_id)} · version: {display(item.version)} ·{" "}
            {display(item.state)}
            {item.proposed ? " · proposed" : ""}
          </small>
        </li>
      ))}
    </ul>
  );
}
function Comparison({
  report,
  task,
}: {
  report: Report;
  task?: NonNullable<Proposal["snapshot"]["tasks"]>[number];
}) {
  return (
    <article className="case">
      <h3>{report.task_id}</h3>
      <p>{task?.baseline.question ?? "Question not recorded"}</p>
      <p>
        Answer changed: {display(report.answer_changed)} · Correctness unknown:{" "}
        {display(report.correctness_unknown)}
      </p>
      <div className="comparison">
        {(["baseline", "candidate"] as const).map((side) => {
          const attempt = report[side];
          const result = attempt?.result;
          const evidence = task?.[side].evidence ?? [];
          return (
            <section key={side}>
              <h4>{side === "baseline" ? "Before" : "After"}</h4>
              {result ? (
                <>
                  <Badge value={result.status} />
                  <p className="answer">
                    {result.answer ?? "No answer — needs information"}
                  </p>
                  <p className="content">{result.reason}</p>
                  <p>Provider: {result.provider}</p>
                  <p>
                    Missing:{" "}
                    {result.missing_information.join(", ") || "None listed"}
                  </p>
                  <p>
                    Citations: {result.used_evidence_ids.join(", ") || "None"}
                  </p>
                  {result.used_evidence_ids
                    .filter(
                      (id) => !evidence.some((item) => item.evidence_id === id),
                    )
                    .map((id) => (
                      <p className="warning" key={id}>
                        Unresolved citation: {id}
                      </p>
                    ))}
                </>
              ) : (
                <p className="warning">
                  Attempt failed: {attempt?.error ?? "No result recorded"}
                </p>
              )}
              <p>
                Matches supplied key:{" "}
                {display(report[`${side}_matches_expected`])}
              </p>
              <p>Project checks: {display(report[`${side}_checks`]?.status)}</p>
              {(report[`${side}_evidence`]?.warnings ?? []).map(
                (warning, i) => (
                  <p className="warning" key={i}>
                    {warning.kind}:{" "}
                    {warning.message ??
                      warning.evidence_ids?.join(", ") ??
                      "Inspect the raw report."}
                    {warning.subject ? ` · subject: ${warning.subject}` : ""}
                  </p>
                ),
              )}
              <details>
                <summary>Visible evidence ({evidence.length})</summary>
                <EvidenceList
                  items={evidence}
                  used={result?.used_evidence_ids}
                />
              </details>
            </section>
          );
        })}
      </div>
    </article>
  );
}
function ProposalView({
  id,
  onChange,
  busy,
  setBusy,
}: {
  id: string;
  onChange: () => void;
  busy: boolean;
  setBusy: (value: boolean) => void;
}) {
  const [revision, setRevision] = useState(0);
  const read = useRead((signal) => api.proposal(id, signal), [id, revision]);
  const [updated, setUpdated] = useState<Proposal>();
  const [action, setAction] = useState<Action>();
  const [reviewer, setReviewer] = useState("");
  const [reason, setReason] = useState("");
  const [category, setCategory] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [notice, setNotice] = useState("");
  const [advice, setAdvice] = useState<Advisory>();
  const lock = useRef(false);
  const [uncertain, setUncertain] = useState(false);
  const value = updated ?? read.data;
  async function decide(event: React.FormEvent) {
    event.preventDefault();
    if (
      !action ||
      !confirmed ||
      !reviewer.trim() ||
      !reason.trim() ||
      lock.current
    )
      return;
    lock.current = true;
    setBusy(true);
    setNotice("Submitting human decision…");
    try {
      const result = await api.decide(
        id,
        action,
        reviewer.trim(),
        reason.trim(),
        category,
      );
      setUpdated(result);
      setAction(undefined);
      setConfirmed(false);
      setNotice(`Decision recorded: ${result.status.replaceAll("_", " ")}.`);
      onChange();
    } catch (error) {
      setAction(undefined);
      setConfirmed(false);
      if (error instanceof ApiError && error.status === 409) {
        setUpdated(undefined);
        setRevision((n) => n + 1);
        setNotice(
          `Conflict: ${error.message} Reloaded the proposal; review current memory versions before another action.`,
        );
      } else {
        setUncertain(true);
        setNotice(
          `Decision not confirmed: ${error instanceof Error ? error.message : error}. No automatic retry. Refresh before deciding whether to retry.`,
        );
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function advisory() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setNotice("Requesting optional Laya advice…");
    try {
      setAdvice(await api.advisory(id));
      setNotice("Advisory request finished. The gate has not changed.");
    } catch (error) {
      setNotice(
        `Laya unavailable: ${error instanceof Error ? error.message : error}`,
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  if (read.loading && !updated) return <p role="status">Loading proposal…</p>;
  if (!value)
    return (
      <section>
        <p role="alert">{read.error ?? "Proposal unavailable"}</p>
        <button onClick={() => setRevision((n) => n + 1)}>
          Retry proposal
        </button>
      </section>
    );
  const gate = value.report.review?.status ?? "unknown";
  const target = value.snapshot.input?.change?.memory_id;
  const before = target ? value.snapshot.guards?.[target] : undefined;
  const reports = value.report.reports ?? [];
  const covered =
    reports.length > 0 &&
    reports.every(
      (item) =>
        item.baseline_matches_expected === true &&
        item.candidate_matches_expected === true &&
        item.baseline.result &&
        item.candidate.result,
    );
  return (
    <section aria-label="Proposal detail">
      <div className="section-heading">
        <div>
          <p className="eyebrow">SAVED REVIEW</p>
          <h2>
            {value.operation} · {target ?? "Target not recorded"}
          </h2>
        </div>
        <Badge value={value.status} />
      </div>
      <p className="mono">{id}</p>
      <p>
        Author: {value.author} · {value.created_at}
      </p>
      <p>
        <Badge value={gate} /> · Saved answer-key comparisons:{" "}
        {covered
          ? "matched for this proposal only"
          : "failed, incomplete, or unknown"}
      </p>
      <p className="muted">
        Matching supplied keys is not proof of general correctness. No
        operation-wide certification is available.
      </p>
      <ul>
        {value.report.review?.reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      {value.snapshot.context_only && (
        <p className="warning">
          Context-only operation: approval records this tested snapshot; it does
          not modify a persistent working-memory session.
        </p>
      )}
      {value.operation === "delete" && (
        <p className="warning">
          Forgetting is reversible. Historical content and report snapshots are
          retained; this is not permanent erasure.
        </p>
      )}
      <div className="comparison">
        <section>
          <h3>Original stored memory</h3>
          <p className="content">
            {before?.content ??
              (before === null
                ? "New memory — no previous version"
                : "Not recorded")}
          </p>
          <small>
            Version: {display(before?.version)} · Source:{" "}
            {display(before?.source)}
          </small>
        </section>
        <section>
          <h3>Proposed change</h3>
          <p className="content">
            {value.snapshot.input?.change?.content ??
              `No replacement text for ${value.operation}`}
          </p>
          <small>Source: {display(value.snapshot.input?.change?.source)}</small>
        </section>
      </div>
      <Json
        label="Summary lineage and guarded source versions"
        value={{
          summary_sources: value.snapshot.input?.change?.summary_sources,
          guards: value.snapshot.guards,
        }}
      />
      <h3>Task comparisons</h3>
      {reports.length ? (
        reports.map((report, i) => (
          <Comparison
            key={`${report.task_id}-${i}`}
            report={report}
            task={value.snapshot.tasks?.find(
              (task) => task.baseline.task_id === report.task_id,
            )}
          />
        ))
      ) : (
        <p className="warning">
          No task reports recorded. Do not assume this operation passed.
        </p>
      )}
      <details>
        <summary>Context inclusion / exclusion</summary>
        <p>
          These are saved visibility snapshots, not automatic relevance-ranking
          traces. Selection reasons were not recorded.
        </p>
        {value.snapshot.tasks?.map((task) => {
          const beforeIds = new Set(
            task.baseline.evidence.map((item) => item.evidence_id),
          );
          const afterIds = new Set(
            task.candidate.evidence.map((item) => item.evidence_id),
          );
          return (
            <div key={task.baseline.task_id}>
              <h4>{task.baseline.task_id}</h4>
              <p>Included after: {[...afterIds].join(", ") || "None"}</p>
              <p>
                Removed from context:{" "}
                {[...beforeIds].filter((id) => !afterIds.has(id)).join(", ") ||
                  "None"}
              </p>
              <p>
                Added to context:{" "}
                {[...afterIds].filter((id) => !beforeIds.has(id)).join(", ") ||
                  "None"}
              </p>
            </div>
          );
        })}
      </details>
      <Json
        label="No-change controls"
        value={value.report.no_change_controls}
      />
      <Json
        label="Provider configuration and provenance"
        value={{
          provider: value.snapshot.provider_configuration,
          provenance: value.snapshot.provenance,
        }}
      />
      <section className="advisory">
        <h3>Laya · experimental advice</h3>
        <p>
          Not requested automatically. Uncalibrated confidence is not an
          approval score.
        </p>
        <button disabled={busy} onClick={advisory}>
          Request Laya advice
        </button>
        {advice && (
          <>
            <p>
              Raw priority: {display(advice.laya.signal?.priority)} · Effective
              priority: {advice.effective_review_priority}
            </p>
            <p>
              Confidence (uncalibrated):{" "}
              {display(advice.laya.signal?.answer_confidence)}
            </p>
            {advice.laya.error && (
              <p className="warning">{advice.laya.error}</p>
            )}
            {((gate === "harmful" && advice.laya.signal?.priority !== "high") ||
              (gate === "inconclusive" &&
                advice.laya.signal?.priority === "low")) && (
              <p className="warning">
                Laya disagrees with the gate. The deterministic safety floor
                takes precedence.
              </p>
            )}
            {advice.report_hash !== value.report_hash && (
              <p className="warning">
                Advice belongs to another report hash; ignore it.
              </p>
            )}
            <p>{advice.limitations}</p>
          </>
        )}
      </section>
      <section className="decision">
        <h3>Human decision</h3>
        <p>
          Reviewer names are self-declared, not authenticated identities. Local
          synthetic use only.
        </p>
        <div className="buttons">
          <button
            disabled={
              busy ||
              uncertain ||
              value.status !== "pending" ||
              gate !== "ready_for_review" ||
              !covered
            }
            onClick={() => {
              setAction("approve");
              setConfirmed(false);
            }}
          >
            Approve
          </button>
          <button
            disabled={busy || uncertain || value.status !== "pending"}
            onClick={() => {
              setAction("reject");
              setConfirmed(false);
            }}
          >
            Reject
          </button>
          <button
            disabled={busy || uncertain || value.status !== "approved"}
            onClick={() => {
              setAction("rollback");
              setConfirmed(false);
            }}
          >
            Roll back
          </button>
          <button
            disabled={busy}
            onClick={() => {
              setUncertain(false);
              setUpdated(undefined);
              setRevision((n) => n + 1);
              onChange();
            }}
          >
            Refresh current state
          </button>
        </div>
        <p>
          Approval is available only for pending, ready-for-review reports. The
          server rechecks all versions and may refuse a stale decision.
        </p>
        {action && (
          <form onSubmit={decide}>
            <h4>Confirm {action}</h4>
            <label>
              Reviewer
              <input
                required
                maxLength={100}
                value={reviewer}
                onChange={(event) => setReviewer(event.target.value)}
                disabled={busy}
              />
            </label>
            <label>
              Feedback category
              <select
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                disabled={busy}
              >
                <option value="">Not categorized</option>
                {[
                  "correctness",
                  "missing_fact",
                  "source_quality",
                  "privacy",
                  "duplicate",
                  "stale_context",
                  "other",
                ].map((value) => (
                  <option key={value} value={value}>
                    {value.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Reason / correction comment
              <textarea
                required
                maxLength={1000}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                disabled={busy}
              />
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
                disabled={busy}
              />
              I reviewed the saved evidence, warnings, and consequences.
            </label>
            <div className="buttons">
              <button
                disabled={
                  busy || !confirmed || !reviewer.trim() || !reason.trim()
                }
              >
                Confirm {action}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setAction(undefined)}
              >
                Cancel
              </button>
            </div>
          </form>
        )}
        <p role="status" aria-live="polite">
          {notice}
        </p>
      </section>
      <h3>Audit and reviewer feedback</h3>
      <ol className="audit">
        {value.audit.map((event) => (
          <li key={event.id}>
            <strong>{event.action}</strong> · {event.actor} · {event.created_at}
            <p>
              {event.feedback_category ? `[${event.feedback_category}] ` : ""}
              {event.reason}
            </p>
            <Json label="Version changes" value={event.version_changes} />
          </li>
        ))}
      </ol>
      <Json
        label="Frozen snapshot and report (including private demo answer keys)"
        value={{
          snapshot: value.snapshot,
          report: value.report,
          snapshot_hash: value.snapshot_hash,
          report_hash: value.report_hash,
        }}
      />
    </section>
  );
}
function MemoryHistory({ id, revision }: { id: string; revision: number }) {
  const read = useRead((signal) => api.history(id, signal), [id, revision]);
  return (
    <section>
      <h2>Memory history · {id}</h2>
      {read.loading ? (
        <p role="status">Loading history…</p>
      ) : read.error ? (
        <p role="alert">{read.error}</p>
      ) : (
        <>
          {!read.data?.length && <p>No history found.</p>}
          {read.data?.map((item) => (
            <article className="case" key={item.version}>
              <h3>
                Version {item.version} · {item.operation}
              </h3>
              {item.is_deleted && <Badge value="forgotten" />}
              <p className="content">{item.content}</p>
              <p>
                Source: {item.source} · Type: {item.memory_type} · Recorded:{" "}
                {item.created_at}
              </p>
              <p className="muted">
                Subject: {display(item.metadata?.subject)} · fact key: {display(item.metadata?.fact_key)} ·
                valid from: {display(item.metadata?.valid_from)} · valid through: {display(item.metadata?.valid_to)} ·
                source available: {display(item.metadata?.source_available)} · origin: {display(item.metadata?.origin)}.
                Declared metadata is not external truth verification.
              </p>
            </article>
          ))}
        </>
      )}
    </section>
  );
}
export default function App() {
  const [tab, setTab] = useState<"proposals" | "memories" | "agent">("proposals");
  const [filter, setFilter] = useState("pending");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [memory, setMemory] = useState<string>();
  const [lookup, setLookup] = useState("");
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const proposals = useRead(
    (signal) => api.proposals(filter, offset, signal),
    [filter, offset, revision],
  );
  const memories = useRead((signal) => api.memories(signal), [revision]);
  const refresh = () => setRevision((n) => n + 1);
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header>
        <div className="brand">
          RecallTrace<span>MEMORY REVIEW</span>
        </div>
        <span className="local">LOCAL · SYNTHETIC DATA ONLY</span>
      </header>
      <div className="intro">
        <p className="eyebrow">REMEMBER WITH EVIDENCE</p>
        <h1>Inspect first. Change deliberately.</h1>
        <p>
          Review frozen memory tests, follow their sources, and make an explicit
          human decision.
        </p>
        <p><a href="./showcase.html">Open the recorded static showcase</a></p>
      </div>
      <nav aria-label="Workspace">
        <button
          aria-pressed={tab === "proposals"}
          disabled={busy}
          onClick={() => setTab("proposals")}
        >
          Review queue
        </button>
        <button
          aria-pressed={tab === "memories"}
          disabled={busy}
          onClick={() => setTab("memories")}
        >
          Memory explorer
        </button>
        <button disabled={busy} onClick={refresh}>
          Refresh lists
        </button>
        <button aria-pressed={tab === "agent"} disabled={busy} onClick={() => setTab("agent")}>
          Agent workspace
        </button>
      </nav>
      <main id="main" tabIndex={-1} className="workspace">
        <aside>
          {tab === "agent" ? <p>Scope is caller-declared, not authentication. Local synthetic use only.</p> : tab === "proposals" ? (
            <>
              <label>
                Proposal status
                <select
                  disabled={busy}
                  value={filter}
                  onChange={(event) => {
                    setFilter(event.target.value);
                    setOffset(0);
                    setSelected(undefined);
                  }}
                >
                  <option value="">All statuses</option>
                  {["pending", "approved", "rejected", "rolled_back"].map(
                    (status) => (
                      <option key={status} value={status}>
                        {status.replaceAll("_", " ")}
                      </option>
                    ),
                  )}
                </select>
              </label>
              {proposals.loading ? (
                <p role="status">Loading queue…</p>
              ) : proposals.error ? (
                <p role="alert">{proposals.error}</p>
              ) : (
                <>
                  <p>{proposals.data?.length ?? 0} proposals on this page</p>
                  {!proposals.data?.length && (
                    <p>
                      No proposals in this view. Create a saved preview through
                      the API; this UI does not seed or mutate memory
                      automatically.
                    </p>
                  )}
                  {proposals.data?.map((item) => (
                    <button
                      className="list-item"
                      aria-pressed={selected === item.proposal_id}
                      disabled={busy}
                      key={item.proposal_id}
                      onClick={() => setSelected(item.proposal_id)}
                    >
                      <strong>
                        {item.operation} ·{" "}
                        {item.snapshot.input?.change?.memory_id ??
                          "Unknown target"}
                      </strong>
                      <Badge value={item.report.review?.status ?? "unknown"} />
                      <small>
                        {item.status} · {item.author}
                      </small>
                    </button>
                  ))}
                </>
              )}
              <div className="buttons">
                <button
                  disabled={busy || proposals.loading || offset === 0}
                  onClick={() => {
                    setOffset((n) => n - 20);
                    setSelected(undefined);
                  }}
                >
                  Previous
                </button>
                <button
                  disabled={
                    busy || proposals.loading || proposals.data?.length !== 20
                  }
                  onClick={() => {
                    setOffset((n) => n + 20);
                    setSelected(undefined);
                  }}
                >
                  Next
                </button>
              </div>
            </>
          ) : (
            <>
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  if (lookup.trim()) setMemory(lookup.trim());
                }}
              >
                <label>
                  Memory ID (including forgotten notes)
                  <input
                    maxLength={100}
                    value={lookup}
                    disabled={busy}
                    onChange={(event) => setLookup(event.target.value)}
                  />
                </label>
                <button disabled={busy || !lookup.trim()}>Open history</button>
              </form>
              {memories.loading ? (
                <p role="status">Loading memories…</p>
              ) : memories.error ? (
                <p role="alert">{memories.error}</p>
              ) : (
                <>
                  {!memories.data?.length && (
                    <p>
                      No active memories. Forgotten versions remain accessible
                      through proposal lineage.
                    </p>
                  )}
                  {memories.data?.map((item) => (
                    <button
                      className="list-item"
                      disabled={busy}
                      key={item.memory_id}
                      aria-pressed={memory === item.memory_id}
                      onClick={() => setMemory(item.memory_id)}
                    >
                      <strong>{item.memory_id}</strong>
                      <small>
                        v{item.version} · {item.memory_type}
                      </small>
                    </button>
                  ))}
                </>
              )}
            </>
          )}
        </aside>
        <div className="detail">
          {tab === "agent" ? <AgentPanel busy={busy} setBusy={setBusy} /> : tab === "proposals" ? (
            selected ? (
              <ProposalView
                key={selected}
                id={selected}
                onChange={refresh}
                busy={busy}
                setBusy={setBusy}
              />
            ) : (
              <section className="empty">
                <h2>Select a saved proposal</h2>
                <p>
                  Reports are fetched from your local API. No fabricated results
                  or automatic writes.
                </p>
              </section>
            )
          ) : memory ? (
            <MemoryHistory key={memory} id={memory} revision={revision} />
          ) : (
            <section className="empty">
              <h2>Select a memory</h2>
              <p>Inspect immutable versions and declared sources.</p>
            </section>
          )}
        </div>
      </main>
      <footer>
        Decision preservation is one part of the memory lifecycle. Lexical retrieval and
        bounded agent traces are experimental; model advice never authorizes writes.
      </footer>
    </>
  );
}
