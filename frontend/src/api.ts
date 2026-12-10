export type Status = "pending" | "approved" | "rejected" | "rolled_back";
export type Action = "approve" | "reject" | "rollback";
export interface Memory {
  memory_id: string;
  version: number;
  content: string;
  memory_type: string;
  source: string;
  operation: string;
  is_deleted: boolean;
  created_at: string;
  metadata?: {
    subject?: string | null;
    fact_key?: string | null;
    valid_from?: string | null;
    valid_to?: string | null;
    source_available?: boolean | null;
    origin?: string;
    message_ids?: string[];
  };
}
export interface Evidence {
  evidence_id: string;
  content: string;
  kind: string;
  subject?: string | null;
  source_id?: string | null;
  version?: number | null;
  state?: string;
  proposed?: boolean;
}
export interface Attempt {
  result: null | {
    status: string;
    answer: string | null;
    reason: string;
    used_evidence_ids: string[];
    missing_information: string[];
    provider: string;
  };
  error: string | null;
}
export interface Report {
  task_id: string;
  baseline: Attempt;
  candidate: Attempt;
  answer_changed: boolean | null;
  baseline_matches_expected: boolean | null;
  candidate_matches_expected: boolean | null;
  correctness_unknown: boolean;
  baseline_checks: { status: string };
  candidate_checks: { status: string };
  baseline_evidence: { warnings: EvidenceWarning[] };
  candidate_evidence: { warnings: EvidenceWarning[] };
}
interface EvidenceWarning {
  kind: string;
  evidence_ids?: string[];
  subject?: string | null;
  message?: string;
}
export interface AnswerKey {
  status: "answered" | "needs_information";
  answer: string | null;
  missing_information: string[] | null;
  author: string;
  source: string;
}
export interface ProposalCase {
  task_id: string;
  question: string;
  facts?: { evidence_id: string; content: string; kind?: string; subject?: string | null }[];
  memories: {
    memory_id: string;
    version: number;
    evidence_id?: string | null;
    subject?: string | null;
    visible: boolean;
  }[];
  expected_baseline?: AnswerKey | null;
  expected_candidate?: AnswerKey | null;
}
export interface RegressionTest {
  regression_id: string;
  name: string;
  source_proposal_id: string;
  source_task_id: string;
  reviewer: string;
  reason: string;
  created_at: string;
  case: ProposalCase & { expected_baseline: AnswerKey; expected_candidate: AnswerKey };
  status: "active" | "retired";
  revision: number;
  lifecycle_hash: string;
  case_hash: string;
  confirmed_principal: string;
  memory_subjects: Record<string, string | null>;
}
export interface MemorySnapshot {
  memory_id: string;
  version: number;
  content: string;
  source: string;
  memory_type: string;
  is_deleted: boolean;
  metadata?: { subject?: string | null };
}
export interface RegressionHistoryEntry {
  revision: number;
  action: "captured" | "retired" | "reconfirmed";
  status: "active" | "retired";
  reviewer: string;
  reason: string;
  confirmed_principal: string;
  created_at: string;
  case_hash: string;
  lifecycle_hash: string;
  case: ProposalCase;
  memory_subjects: Record<string, string | null>;
  dependency_snapshots: Record<string, MemorySnapshot | null> | null;
}
export interface RegressionDetail {
  test: RegressionTest;
  history: RegressionHistoryEntry[];
  current_memories: Record<string, MemorySnapshot | null>;
  dependencies_hash: string;
}
export interface RetireRegression {
  expected_revision: number;
  expected_case_hash: string;
  reviewer: string;
  reason: string;
  confirmed: true;
}
export interface ReconfirmRegression extends RetireRegression {
  expected: AnswerKey;
  expected_dependencies_hash: string;
}
export interface CaptureRegression {
  task_id: string;
  name: string;
  reviewer: string;
  reason: string;
  expected: AnswerKey;
  confirmed: true;
}
export interface Proposal {
  proposal_id: string;
  status: Status;
  operation: string;
  author: string;
  created_at: string;
  report_hash: string;
  snapshot_hash: string;
  snapshot: {
    context_only?: boolean;
    regressions?: {
      regression_id: string;
      case_hash: string;
      task_id: string;
      revision?: number;
      lifecycle_hash?: string;
    }[];
    regression_registry?: {
      regression_id: string;
      status: "active" | "retired";
      revision: number;
      case_hash: string;
      lifecycle_hash: string;
    }[];
    checkers?: Record<string, string[]>;
    input?: {
      change?: {
        memory_id: string;
        content?: string | null;
        source?: string;
        summary_sources?: { memory_id: string; version: number }[];
      };
      cases?: ProposalCase[];
    };
    guards?: Record<
      string,
      {
        content: string;
        version: number;
        source: string;
        memory_type: string;
        is_deleted: boolean;
      } | null
    >;
    tasks?: {
      baseline: { question: string; task_id: string; evidence: Evidence[] };
      candidate: { evidence: Evidence[] };
    }[];
    provider_configuration?: Record<string, unknown>;
    provenance?: Record<string, unknown>;
  };
  report: {
    review?: { status: string; reasons: string[] };
    reports?: Report[];
    no_change_controls?: Report[];
    active_memory_writes?: number;
  };
  applied_versions: Record<string, unknown>;
  rollback_versions: Record<string, unknown>;
  audit: {
    id: number;
    action: string;
    actor: string;
    reason: string;
    created_at: string;
    feedback_category?: string | null;
    version_changes: Record<string, unknown>;
  }[];
}
export interface Advisory {
  proposal_id: string;
  report_hash: string;
  laya: {
    signal: { priority: string; answer_confidence: number } | null;
    error: string | null;
  };
  effective_review_priority: string;
  limitations: string;
  authorizes_application: false;
}
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch("/api" + path, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok)
    throw new ApiError(
      response.status,
      typeof body?.detail === "string"
        ? body.detail
        : `Request failed (${response.status}). Check the API and retry deliberately.`,
    );
  if (body === null) throw new ApiError(502, "The API returned an invalid JSON response.");
  return body as T;
}
function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function text(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}
function optionalText(value: unknown): boolean {
  return value === undefined || value === null || text(value);
}
function answerKey(value: unknown): value is AnswerKey {
  if (!record(value) || !text(value.author) || !text(value.source)) return false;
  const missing = value.missing_information;
  if (missing !== null && (!Array.isArray(missing) || !missing.every(text))) return false;
  return value.status === "answered"
    ? text(value.answer) && (missing === null || (Array.isArray(missing) && missing.length === 0))
    : value.status === "needs_information" && value.answer === null;
}
function proposalCase(value: unknown): value is ProposalCase {
  if (
    !record(value) ||
    !text(value.task_id) ||
    !text(value.question) ||
    !Array.isArray(value.memories) ||
    !value.memories.every(
      (ref: unknown) =>
        record(ref) &&
        text(ref.memory_id) &&
        typeof ref.version === "number" &&
        Number.isSafeInteger(ref.version) &&
        ref.version >= 1 &&
        typeof ref.visible === "boolean" &&
        optionalText(ref.evidence_id) &&
        optionalText(ref.subject),
    )
  )
    return false;
  if (
    value.facts !== undefined &&
    (!Array.isArray(value.facts) ||
      !value.facts.every(
        (fact: unknown) =>
          record(fact) &&
          text(fact.evidence_id) &&
          text(fact.content) &&
          optionalText(fact.subject) &&
          (fact.kind === undefined || fact.kind === "fact" || fact.kind === "context"),
      ))
  )
    return false;
  return [value.expected_baseline, value.expected_candidate].every((key) => key == null || answerKey(key));
}
function positiveRevision(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 1;
}
function lifecycleStatus(value: unknown): boolean {
  return value === "active" || value === "retired";
}
function subjects(value: unknown): boolean {
  return record(value) && Object.values(value).every((item) => item === null || text(item));
}
function snapshots(value: unknown): boolean {
  return (
    record(value) &&
    Object.entries(value).every(
      ([id, item]) =>
        item === null ||
        (record(item) &&
          item.memory_id === id &&
          positiveRevision(item.version) &&
          typeof item.content === "string" &&
          typeof item.source === "string" &&
          text(item.memory_type) &&
          typeof item.is_deleted === "boolean" &&
          (item.metadata === undefined || (record(item.metadata) && optionalText(item.metadata.subject)))),
    )
  );
}
function regression(value: unknown): RegressionTest {
  if (
    !record(value) ||
    ![
      value.regression_id,
      value.name,
      value.source_proposal_id,
      value.source_task_id,
      value.reviewer,
      value.reason,
      value.created_at,
    ].every(text) ||
    !proposalCase(value.case) ||
    value.case.memories.length === 0 ||
    !answerKey(value.case.expected_baseline) ||
    !answerKey(value.case.expected_candidate) ||
    value.case.task_id !== value.source_task_id ||
    !lifecycleStatus(value.status) ||
    !positiveRevision(value.revision) ||
    !text(value.case_hash) ||
    !text(value.lifecycle_hash) ||
    !text(value.confirmed_principal) ||
    !subjects(value.memory_subjects) ||
    !value.case.memories.every((ref) => Object.prototype.hasOwnProperty.call(value.memory_subjects, ref.memory_id))
  ) {
    throw new ApiError(502, "Invalid regression test response.");
  }
  return value as unknown as RegressionTest;
}
function regressionDetail(value: unknown, id: string): RegressionDetail {
  const invalid = () => new ApiError(502, "Invalid regression detail response or source identity.");
  if (!record(value)) throw invalid();
  const test = regression(value.test);
  if (
    test.regression_id !== id ||
    !text(value.dependencies_hash) ||
    !snapshots(value.current_memories) ||
    !test.case.memories.every((ref) => Object.prototype.hasOwnProperty.call(value.current_memories, ref.memory_id)) ||
    !Array.isArray(value.history) ||
    value.history.length !== test.revision
  )
    throw invalid();
  for (const [index, entry] of value.history.entries()) {
    if (
      !record(entry) ||
      entry.revision !== index + 1 ||
      !lifecycleStatus(entry.status) ||
      ![
        entry.reviewer,
        entry.reason,
        entry.confirmed_principal,
        entry.created_at,
        entry.case_hash,
        entry.lifecycle_hash,
      ].every(text) ||
      !proposalCase(entry.case) ||
      entry.case.memories.length === 0 ||
      entry.case.task_id !== test.source_task_id ||
      !answerKey(entry.case.expected_baseline) ||
      !answerKey(entry.case.expected_candidate) ||
      !subjects(entry.memory_subjects) ||
      !entry.case.memories.every((ref) => Object.prototype.hasOwnProperty.call(entry.memory_subjects, ref.memory_id)) ||
      !(
        entry.dependency_snapshots === null ||
        (snapshots(entry.dependency_snapshots) &&
          entry.case.memories.every((ref) =>
            Object.prototype.hasOwnProperty.call(entry.dependency_snapshots, ref.memory_id),
          ))
      ) ||
      (index === 0
        ? entry.action !== "captured" || entry.status !== "active"
        : entry.action === "retired"
          ? entry.status !== "retired" || value.history[index - 1].status !== "active"
          : entry.action !== "reconfirmed" || entry.status !== "active")
    )
      throw invalid();
  }
  const latest = value.history[value.history.length - 1];
  if (
    latest.case_hash !== test.case_hash ||
    latest.lifecycle_hash !== test.lifecycle_hash ||
    latest.status !== test.status ||
    latest.confirmed_principal !== test.confirmed_principal
  )
    throw invalid();
  return value as unknown as RegressionDetail;
}
function proposal(value: Proposal): Proposal {
  if (
    !value ||
    typeof value.proposal_id !== "string" ||
    !["pending", "approved", "rejected", "rolled_back"].includes(value.status) ||
    !value.snapshot ||
    !value.report ||
    !Array.isArray(value.audit)
  )
    throw new ApiError(502, "Invalid proposal response. Actions are unavailable.");
  if (
    (value.report.review && !Array.isArray(value.report.review.reasons)) ||
    (value.report.reports !== undefined && !Array.isArray(value.report.reports)) ||
    (value.snapshot.tasks !== undefined && !Array.isArray(value.snapshot.tasks))
  ) {
    throw new ApiError(502, "Invalid report collections. Actions are unavailable.");
  }
  const cases = value.snapshot.input?.cases;
  if (cases !== undefined && (!Array.isArray(cases) || !cases.every(proposalCase)))
    throw new ApiError(502, "Invalid proposal cases. Actions are unavailable.");
  const checkers = value.snapshot.checkers;
  if (
    checkers !== undefined &&
    (!record(checkers) || !Object.values(checkers).every((items: unknown) => Array.isArray(items) && items.every(text)))
  )
    throw new ApiError(502, "Invalid frozen checkers. Actions are unavailable.");
  const lineage = value.snapshot.regressions;
  if (
    lineage !== undefined &&
    (!Array.isArray(lineage) ||
      !lineage.every(
        (item: unknown) =>
          record(item) &&
          text(item.regression_id) &&
          text(item.case_hash) &&
          text(item.task_id) &&
          (item.revision === undefined || positiveRevision(item.revision)) &&
          (item.lifecycle_hash === undefined || text(item.lifecycle_hash)),
      ))
  )
    throw new ApiError(502, "Invalid regression lineage. Actions are unavailable.");
  const registry = value.snapshot.regression_registry;
  if (
    registry !== undefined &&
    (!Array.isArray(registry) ||
      !registry.every(
        (item: unknown) =>
          record(item) &&
          text(item.regression_id) &&
          lifecycleStatus(item.status) &&
          positiveRevision(item.revision) &&
          text(item.case_hash) &&
          text(item.lifecycle_hash),
      ))
  )
    throw new ApiError(502, "Invalid regression registry. Actions are unavailable.");
  for (const item of value.report.reports ?? []) {
    if (!item || typeof item.task_id !== "string") throw new ApiError(502, "Invalid task report.");
    for (const side of ["baseline", "candidate"] as const) {
      const result = item[side]?.result;
      if (result && (!Array.isArray(result.used_evidence_ids) || !Array.isArray(result.missing_information)))
        throw new ApiError(502, "Invalid answer evidence.");
      const warnings = item[`${side}_evidence`]?.warnings;
      if (warnings !== undefined && !Array.isArray(warnings)) throw new ApiError(502, "Invalid evidence warnings.");
    }
  }
  for (const task of value.snapshot.tasks ?? []) {
    if (
      !task?.baseline ||
      !task?.candidate ||
      !Array.isArray(task.baseline.evidence) ||
      !Array.isArray(task.candidate.evidence)
    )
      throw new ApiError(502, "Invalid context snapshot.");
  }
  return value;
}
function memoryList(values: Memory[]): Memory[] {
  if (
    !Array.isArray(values) ||
    values.some(
      (item) =>
        !item ||
        typeof item.memory_id !== "string" ||
        typeof item.version !== "number" ||
        typeof item.content !== "string",
    )
  )
    throw new ApiError(502, "Invalid memory list.");
  return values;
}
export const api = {
  regressionDetail: async (id: string, signal?: AbortSignal) =>
    regressionDetail(await request<unknown>(`/regression-tests/${encodeURIComponent(id)}`, { signal }), id),
  retireRegression: async (id: string, payload: RetireRegression) =>
    regressionDetail(
      await request<unknown>(`/regression-tests/${encodeURIComponent(id)}/retire`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
      id,
    ),
  reconfirmRegression: async (id: string, payload: ReconfirmRegression) =>
    regressionDetail(
      await request<unknown>(`/regression-tests/${encodeURIComponent(id)}/reconfirm`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
      id,
    ),
  regressions: async (memoryId: string, options: { signal?: AbortSignal; limit?: number; offset?: number } = {}) => {
    const params = new URLSearchParams({
      memory_id: memoryId,
      limit: String(options.limit ?? 50),
    });
    if (options.offset) params.set("offset", String(options.offset));
    const values = await request<RegressionTest[]>(`/regression-tests?${params}`, {
      signal: options.signal,
    });
    if (!Array.isArray(values)) throw new ApiError(502, "Invalid regression test list.");
    return values.map(regression);
  },
  captureRegression: async (id: string, payload: CaptureRegression) => {
    const value = regression(
      await request<unknown>(`/memory-proposals/${encodeURIComponent(id)}/regressions`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    );
    if (value.source_proposal_id !== id || value.source_task_id !== payload.task_id)
      throw new ApiError(502, "Regression response belongs to another source.");
    return value;
  },
  agentRun: (payload: Record<string, unknown>) =>
    request<AgentRun>("/agent/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  proposals: async (status: string, offset: number, signal?: AbortSignal) => {
    const values = await request<Proposal[]>(
      `/memory-proposals?limit=20&offset=${offset}${status ? `&status=${encodeURIComponent(status)}` : ""}`,
      { signal },
    );
    if (!Array.isArray(values)) throw new ApiError(502, "Invalid proposal list.");
    return values.map(proposal);
  },
  proposal: async (id: string, signal?: AbortSignal) =>
    proposal(
      await request<Proposal>(`/memory-proposals/${encodeURIComponent(id)}`, {
        signal,
      }),
    ),
  memories: async (signal?: AbortSignal) => memoryList(await request<Memory[]>("/memories", { signal })),
  history: async (id: string, signal?: AbortSignal) =>
    memoryList(
      await request<Memory[]>(`/memories/${encodeURIComponent(id)}/history`, {
        signal,
      }),
    ),
  decide: async (id: string, action: Action, reviewer: string, reason: string, category: string) =>
    proposal(
      await request<Proposal>(`/memory-proposals/${encodeURIComponent(id)}/${action}`, {
        method: "POST",
        body: JSON.stringify({
          reviewer,
          reason,
          ...(category ? { feedback_category: category } : {}),
        }),
      }),
    ),
  advisory: async (id: string) => {
    const value = await request<Advisory>(`/memory-proposals/${encodeURIComponent(id)}/advisory`, {
      method: "POST",
    });
    if (
      !value ||
      value.proposal_id !== id ||
      typeof value.report_hash !== "string" ||
      !value.laya ||
      value.authorizes_application !== false
    )
      throw new ApiError(502, "Invalid advisory response. Ignore this advice.");
    return value;
  },
};

export interface AgentRun {
  result: { answer: string | null; reason: string; missing_information: string[] } | null;
  error: string | null;
  trace: {
    step: number;
    tool: string;
    status: string;
    elapsed_seconds: number;
    retrieval?: {
      evidence: Evidence[];
      trace: { memory_id: string; version: number; reason: string; score?: number }[];
      warnings: unknown[];
      context_characters: number;
      hits: number;
      ranking: string;
    };
    error?: string;
    proposal_id?: string;
  }[];
  active_memory_writes: number;
  model_calls: number;
  elapsed_seconds: number;
  limitations: string;
}
