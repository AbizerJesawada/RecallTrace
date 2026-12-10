import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import "./showcase.css";

type Example = {
  id: string;
  title: string;
  operation: string;
  gate: string;
  tone: "clean" | "harmful" | "unknown";
  before: string;
  after: string;
  baselineAnswer: string;
  candidateAnswer: string;
  explanation: string;
  source: string;
  memoryId: string;
  action: string;
};

// These are labelled illustrations from the deterministic synthetic UI seed,
// not an API response and not a live Ollama or Laya result.
const examples: Example[] = [
  {
    id: "clean",
    title: "A useful correction",
    operation: "Update",
    gate: "Ready for human review",
    tone: "clean",
    before: "Project uses Python 3.11.",
    after: "Project uses Python 3.11 (confirmed).",
    baselineAnswer: "Yes",
    candidateAnswer: "Yes",
    explanation:
      "The answer is preserved. A reviewer can inspect the source and approve the change; rollback remains available afterward.",
    source: "synthetic UI fixture · version 1",
    memoryId: "demo-clean-python",
    action: "Human approval required",
  },
  {
    id: "harmful",
    title: "A harmful rewrite",
    operation: "Update",
    gate: "Blocked as harmful",
    tone: "harmful",
    before: "Project uses Python 3.11.",
    after: "Project uses Python 3.9.",
    baselineAnswer: "Yes",
    candidateAnswer: "No",
    explanation:
      "Changing this fact flips the answer to the synthetic NovaLib compatibility question. The server-side gate blocks approval.",
    source: "synthetic UI fixture · version 1",
    memoryId: "demo-harmful-python",
    action: "Approval blocked",
  },
  {
    id: "unknown",
    title: "A missing answer key",
    operation: "Update",
    gate: "Inconclusive",
    tone: "unknown",
    before: "Project uses Python 3.11.",
    after: "Project uses Python 3.11 (confirmed).",
    baselineAnswer: "Yes",
    candidateAnswer: "Correctness unknown",
    explanation:
      "The candidate's expected answer was not supplied. An unchanged-looking memory is not permission to approve without a trustworthy key.",
    source: "synthetic UI fixture · version 1",
    memoryId: "demo-unknown-python",
    action: "Review evidence before proceeding",
  },
];

function Showcase() {
  const [selectedId, setSelectedId] = useState("harmful");
  const selected = examples.find((item) => item.id === selectedId) ?? examples[0];
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className="site-header">
        <a className="wordmark" href="./showcase.html" aria-label="RecallTrace showcase home">
          Recall<span>Trace</span>
        </a>
        <nav aria-label="Showcase sections">
          <a href="#examples">Examples</a>
          <a href="#lifecycle">Memory lifecycle</a>
          <a href="#measurements">Measurements</a>
          <a href="#limits">Limits</a>
        </nav>
        <span className="header-label">RECORDED · SYNTHETIC</span>
      </header>
      <main id="main" tabIndex={-1}>
        <section className="hero" aria-labelledby="hero-title">
          <div>
            <p className="kicker">AGENT MEMORY · HUMAN REVIEW</p>
            <h1 id="hero-title">What breaks when an AI agent changes its memory?</h1>
            <p className="lead">
              RecallTrace previews a memory operation, compares the decision before and after, and asks a human to
              review the evidence before any active write.
            </p>
            <div className="hero-actions">
              <a className="primary-link" href="#examples">
                Explore a recorded example
              </a>
              <a href="#limits">Read the limitations</a>
            </div>
          </div>
          <div className="hero-card" aria-label="Safety boundary summary">
            <span className="card-index">01 / THE BOUNDARY</span>
            <p>Memory proposal</p>
            <b>→</b>
            <p>Before / after test</p>
            <b>→</b>
            <p>Human review</p>
            <b>→</b>
            <p>Versioned apply or rollback</p>
            <small>No live API, model call, or memory write happens on this page.</small>
          </div>
        </section>

        <section id="examples" className="section-block" aria-labelledby="examples-title">
          <div className="section-intro">
            <p className="kicker">EXPLORE THE GATE</p>
            <h2 id="examples-title">Three outcomes, one rule: inspect before applying.</h2>
            <p>
              These are precomputed illustrations from the deterministic demo seed—not live inference. Choose a case to
              compare its synthetic answers and memory versions.
            </p>
          </div>
          <div className="example-layout">
            <div className="example-list" role="group" aria-label="Recorded examples">
              {examples.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`example-choice ${selected.id === item.id ? "selected" : ""}`}
                  aria-pressed={selected.id === item.id}
                  onClick={() => setSelectedId(item.id)}
                >
                  <span className="choice-operation">
                    {item.operation} · {item.memoryId}
                  </span>
                  <strong>{item.title}</strong>
                  <span>{item.gate}</span>
                </button>
              ))}
            </div>
            <article className={`example-detail tone-${selected.tone}`} aria-live="polite" aria-atomic="true">
              <div className="detail-header">
                <span className="card-index">RECORDED CASE / {selected.id.toUpperCase()}</span>
                <span className="gate">{selected.gate}</span>
              </div>
              <h3>{selected.title}</h3>
              <p>{selected.explanation}</p>
              <div className="before-after">
                <section>
                  <h4>Before · v1</h4>
                  <p className="memory-quote">{selected.before}</p>
                  <p>
                    Answer: <strong>{selected.baselineAnswer}</strong>
                  </p>
                </section>
                <section>
                  <h4>Proposed candidate</h4>
                  <p className="memory-quote">{selected.after}</p>
                  <p>
                    Answer: <strong>{selected.candidateAnswer}</strong>
                  </p>
                </section>
              </div>
              <dl className="evidence-meta">
                <div>
                  <dt>Memory ID</dt>
                  <dd>{selected.memoryId}</dd>
                </div>
                <div>
                  <dt>Source</dt>
                  <dd>{selected.source}</dd>
                </div>
                <div>
                  <dt>Next action</dt>
                  <dd>{selected.action}</dd>
                </div>
              </dl>
            </article>
          </div>
        </section>

        <section id="lifecycle" className="section-block alternate" aria-labelledby="lifecycle-title">
          <div className="section-intro">
            <p className="kicker">BEYOND A SINGLE EDIT</p>
            <h2 id="lifecycle-title">Follow a fact through its life.</h2>
            <p>
              The local system tests these stages with synthetic records. The static steps below explain the workflow;
              they do not perform it.
            </p>
          </div>
          <ol className="timeline">
            <li>
              <span>01</span>
              <div>
                <h3>Propose a useful fact</h3>
                <p>
                  A source-linked note is proposed. Greetings, secrets, duplicates, and ambiguous subjects are not
                  silently promoted.
                </p>
              </div>
            </li>
            <li>
              <span>02</span>
              <div>
                <h3>Review and remember</h3>
                <p>
                  Preservation tests run first. A person checks the report and approves an active version; a later
                  session can retrieve it.
                </p>
              </div>
            </li>
            <li>
              <span>03</span>
              <div>
                <h3>Build a bounded context</h3>
                <p>
                  Retrieval filters wrong subjects, expired or unavailable sources, conflicts, and old versions.
                  Exclusion reasons remain visible.
                </p>
              </div>
            </li>
            <li>
              <span>04</span>
              <div>
                <h3>Summarize, forget, or restore</h3>
                <p>
                  Protected facts are checked across repeated summaries. Forgetting hides a note from use but keeps
                  history for rollback; it is not permanent erasure.
                </p>
              </div>
            </li>
          </ol>
          <div className="trace-samples" aria-label="Synthetic memory lifecycle snapshots">
            <article>
              <span className="trace-tag">LATER SESSION · RETRIEVE</span>
              <h3>Find the saved delivery fact</h3>
              <p>
                <strong>ORDER-003</strong> has a source-linked note: delivered on 2026-09-05. A later session retrieves
                the current version for the same order; unrelated orders stay out of context.
              </p>
              <small>Expected fixture behavior · shipping confirmation · version 1</small>
            </article>
            <article>
              <span className="trace-tag">VALIDITY · EXCLUDE</span>
              <h3>Leave the expired offer out</h3>
              <p>
                An old 90-day offer expired on 2026-08-31. A September return question must not treat it as current
                evidence. The retrieval trace records an <code>expired</code> exclusion.
              </p>
              <small>Expected fixture behavior · old policy source</small>
            </article>
            <article>
              <span className="trace-tag">SUMMARY · PROTECT</span>
              <h3>Keep the exception</h3>
              <p>
                A short policy summary must retain “personalized items qualify only when defective.” Repeated-summary
                checks compare against the original source, not only the previous summary.
              </p>
              <small>Synthetic policy V2 · protected-fact test</small>
            </article>
            <article>
              <span className="trace-tag">FORGET · RESTORE</span>
              <h3>Notice the lost answer</h3>
              <p>
                After the only delivery-date note is hidden, the return-window decision needs more information. A
                reviewer can restore a prior version; history and backups still retain content.
              </p>
              <small>Expected forgotten-fact scenario · reversible forgetting, not erasure</small>
            </article>
          </div>
        </section>

        <section id="measurements" className="section-block" aria-labelledby="measurements-title">
          <div className="section-intro">
            <p className="kicker">MEASURED, NOT PROMISED</p>
            <h2 id="measurements-title">Small development checks exposed real limits.</h2>
          </div>
          <div className="metric-grid">
            <div>
              <strong>11</strong>
              <span>Synthetic labelled lifecycle tasks in two development domains</span>
            </div>
            <div>
              <strong>0.778</strong>
              <span>Retrieval recall at two notes; two paraphrases still missed</span>
            </div>
            <div>
              <strong>3 / 4</strong>
              <span>Strictly scored agent answers in a tiny live Ollama pilot</span>
            </div>
            <div>
              <strong>12 / 12</strong>
              <span>Raw Laya harmful-priority misses in a synthetic operation pilot</span>
            </div>
          </div>
          <p className="measurement-note">
            The separate 12-task held-out run missed its predeclared targets: retrieval found 6/10 required notes and
            the live Granite agent scored 7/12 exactly. Raw Laya missed all 12 harmful-priority holdout cases. Laya
            remains advisory and cannot weaken the deterministic safety gate. Fake-provider tests and live-model
            observations are separate; none of these numbers is a general accuracy estimate.
          </p>
        </section>

        <section id="limits" className="section-block limit-panel" aria-labelledby="limits-title">
          <div>
            <p className="kicker">WHAT THIS PAGE IS NOT</p>
            <h2 id="limits-title">A safe portfolio walkthrough, not a public agent service.</h2>
          </div>
          <ul>
            <li>No API request, model inference, or database write is made here.</li>
            <li>Examples are synthetic and precomputed; labels have not received independent human adjudication.</li>
            <li>
              The local interactive workspace is unauthenticated. Do not expose it publicly or use real customer data.
            </li>
            <li>Reversible forgetting retains history and backups; it is not permanent deletion.</li>
          </ul>
          <p>
            For reproducible local tests and source code, see the README and evaluation protocol in the repository. The
            interactive review workspace is available only in the packaged localhost demo.
          </p>
        </section>
      </main>
      <footer>
        <span>RecallTrace · synthetic static showcase</span>
        <a href="#main">Back to top</a>
      </footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Showcase />
  </StrictMode>,
);
