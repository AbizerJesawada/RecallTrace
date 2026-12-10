import { useRef, useState } from "react";
import { api, type AgentRun } from "./api";

export default function AgentPanel({ busy, setBusy }: { busy: boolean; setBusy: (busy: boolean) => void }) {
  const [question, setQuestion] = useState("");
  const [subject, setSubject] = useState("");
  const [session, setSession] = useState("");
  const [asOf, setAsOf] = useState("");
  const [model, setModel] = useState("granite4.2:8b");
  const [result, setResult] = useState<AgentRun>();
  const [error, setError] = useState("");
  const locked = useRef(false);
  async function run(event: React.FormEvent) {
    event.preventDefault();
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    setResult(undefined);
    try {
      const value = await api.agentRun({ question, subject, session_id: session, as_of: asOf, model });
      if (value.active_memory_writes !== 0 || !Array.isArray(value.trace)) throw new Error("Invalid agent report");
      setResult(value);
    } catch (failure) {
      setError(String(failure instanceof Error ? failure.message : failure));
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  return (
    <section aria-label="Agent workspace">
      <h2>Bounded memory agent</h2>
      <p>
        Live local Ollama calls, not prerecorded results. No active memory writes. This UI supplies no preservation
        cases; save proposals require independently supplied API cases and human review.
      </p>
      <form onSubmit={run}>
        <label>
          Question
          <input
            required
            maxLength={2000}
            value={question}
            disabled={busy}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <label>
          Subject scope
          <input
            required
            maxLength={100}
            value={subject}
            disabled={busy}
            onChange={(e) => setSubject(e.target.value)}
          />
        </label>
        <label>
          Conversation session
          <input
            required
            maxLength={100}
            value={session}
            disabled={busy}
            onChange={(e) => setSession(e.target.value)}
          />
        </label>
        <label>
          Facts valid on
          <input required type="date" value={asOf} disabled={busy} onChange={(e) => setAsOf(e.target.value)} />
        </label>
        <label>
          Local model
          <input required maxLength={100} value={model} disabled={busy} onChange={(e) => setModel(e.target.value)} />
        </label>
        <button disabled={busy}>{busy ? "Running bounded agent…" : "Run local agent"}</button>
      </form>
      {error && <p role="alert">{error} No automatic retry; the server may have finished a pending proposal.</p>}
      {result && (
        <>
          <p role="status">{result.result?.answer ?? result.error ?? "Needs information"}</p>
          <p>{result.result?.reason}</p>
          <p>
            Model calls: {result.model_calls} · elapsed: {result.elapsed_seconds.toFixed(2)}s · active writes:{" "}
            {result.active_memory_writes}
          </p>
          <p>{result.limitations}</p>
          <h3>Actual tool and context trace</h3>
          <ol>
            {result.trace.map((step) => (
              <li key={step.step}>
                <strong>
                  {step.tool}: {step.status}
                </strong>
                <p>{step.error}</p>
                {step.retrieval && (
                  <>
                    <p>
                      {step.retrieval.hits} hits · {step.retrieval.context_characters} context characters ·{" "}
                      {step.retrieval.ranking}
                    </p>
                    <ul>
                      {step.retrieval.trace.map((note) => (
                        <li key={note.memory_id}>
                          {note.memory_id} v{note.version}: {note.reason}
                          {note.score !== undefined ? ` (score ${note.score})` : ""}
                        </li>
                      ))}
                    </ul>
                    <details>
                      <summary>Retrieved evidence and warnings</summary>
                      <pre>{JSON.stringify(step.retrieval, null, 2)}</pre>
                    </details>
                  </>
                )}
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
