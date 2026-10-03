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
    input?: {
      change?: {
        memory_id: string;
        content?: string | null;
        source?: string;
        summary_sources?: { memory_id: string; version: number }[];
      };
      cases?: unknown[];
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
export async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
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
  if (body === null)
    throw new ApiError(502, "The API returned an invalid JSON response.");
  return body as T;
}
function proposal(value: Proposal): Proposal {
  if (
    !value ||
    typeof value.proposal_id !== "string" ||
    !["pending", "approved", "rejected", "rolled_back"].includes(
      value.status,
    ) ||
    !value.snapshot ||
    !value.report ||
    !Array.isArray(value.audit)
  )
    throw new ApiError(
      502,
      "Invalid proposal response. Actions are unavailable.",
    );
  if (
    (value.report.review && !Array.isArray(value.report.review.reasons)) ||
    (value.report.reports !== undefined &&
      !Array.isArray(value.report.reports)) ||
    (value.snapshot.tasks !== undefined && !Array.isArray(value.snapshot.tasks))
  ) {
    throw new ApiError(
      502,
      "Invalid report collections. Actions are unavailable.",
    );
  }
  for (const item of value.report.reports ?? []) {
    if (!item || typeof item.task_id !== "string")
      throw new ApiError(502, "Invalid task report.");
    for (const side of ["baseline", "candidate"] as const) {
      const result = item[side]?.result;
      if (
        result &&
        (!Array.isArray(result.used_evidence_ids) ||
          !Array.isArray(result.missing_information))
      )
        throw new ApiError(502, "Invalid answer evidence.");
      const warnings = item[`${side}_evidence`]?.warnings;
      if (warnings !== undefined && !Array.isArray(warnings))
        throw new ApiError(502, "Invalid evidence warnings.");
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
  agentRun: (payload: Record<string, unknown>) => request<AgentRun>("/agent/run", {
    method: "POST", body: JSON.stringify(payload),
  }),
  proposals: async (status: string, offset: number, signal?: AbortSignal) => {
    const values = await request<Proposal[]>(
      `/memory-proposals?limit=20&offset=${offset}${status ? `&status=${encodeURIComponent(status)}` : ""}`,
      { signal },
    );
    if (!Array.isArray(values))
      throw new ApiError(502, "Invalid proposal list.");
    return values.map(proposal);
  },
  proposal: async (id: string, signal?: AbortSignal) =>
    proposal(
      await request<Proposal>(`/memory-proposals/${encodeURIComponent(id)}`, {
        signal,
      }),
    ),
  memories: async (signal?: AbortSignal) =>
    memoryList(await request<Memory[]>("/memories", { signal })),
  history: async (id: string, signal?: AbortSignal) =>
    memoryList(
      await request<Memory[]>(`/memories/${encodeURIComponent(id)}/history`, {
        signal,
      }),
    ),
  decide: async (
    id: string,
    action: Action,
    reviewer: string,
    reason: string,
    category: string,
  ) =>
    proposal(
      await request<Proposal>(
        `/memory-proposals/${encodeURIComponent(id)}/${action}`,
        {
          method: "POST",
          body: JSON.stringify({
            reviewer,
            reason,
            ...(category ? { feedback_category: category } : {}),
          }),
        },
      ),
    ),
  advisory: async (id: string) => {
    const value = await request<Advisory>(
      `/memory-proposals/${encodeURIComponent(id)}/advisory`,
      {
        method: "POST",
      },
    );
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
  trace: { step: number; tool: string; status: string; elapsed_seconds: number;
    retrieval?: { evidence: Evidence[]; trace: { memory_id: string; version: number; reason: string; score?: number }[];
      warnings: unknown[]; context_characters: number; hits: number; ranking: string };
    error?: string; proposal_id?: string;
  }[];
  active_memory_writes: number;
  model_calls: number;
  elapsed_seconds: number;
  limitations: string;
}
