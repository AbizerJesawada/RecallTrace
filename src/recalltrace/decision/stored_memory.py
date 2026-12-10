"""Resolve exact active memory versions into immutable task inputs."""

import hashlib
import json
from dataclasses import dataclass, replace

from sqlalchemy.orm import Session

from recalltrace.decision.task_models import TaskEvidence, TaskRequest
from recalltrace.memory.proposal_schemas import ProposalCreate, StoredMemoryReference
from recalltrace.memory.store import get_latest_memory_version
from recalltrace.memory.table import MemoryVersionRow
from recalltrace.memory.metadata import read_metadata


class StoredMemoryConflict(ValueError):
    """A preview or decision no longer refers to the current stored version."""


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def memory_snapshot(row: MemoryVersionRow | None) -> dict | None:
    if row is None:
        return None
    value = {
        "row_id": row.id,
        "memory_id": row.memory_id,
        "branch": row.branch,
        "version": row.version,
        "content": row.content,
        "memory_type": row.memory_type,
        "source": row.source,
        "is_deleted": row.is_deleted,
        "parent_id": row.parent_id,
        "operation": row.operation,
    }
    metadata = read_metadata(row).model_dump(mode="json", exclude_defaults=True)
    if metadata:
        value["metadata"] = metadata
    return value


def assert_current_snapshots(session: Session, guards: dict) -> None:
    """Validate every tested stored dependency, including absence for an add."""

    for memory_id, expected in guards.items():
        actual = memory_snapshot(get_latest_memory_version(session, memory_id, "active"))
        if actual != expected:
            raise StoredMemoryConflict(
                f"Memory '{memory_id}' changed; create and test a fresh proposal."
            )


@dataclass(frozen=True, slots=True)
class ResolvedProposal:
    guards: dict
    pairs: tuple[tuple[TaskRequest, TaskRequest], ...]


def resolve_proposal(
    session: Session, payload: ProposalCreate, *, preserve_case_context: bool = False,
) -> ResolvedProposal:
    """Resolve database text. Internal regression replays preserve original context.

    The replay adapter mutates only evidence already referenced by the confirmed
    case; it never injects additional summarization sources into that context.
    This option is not exposed in the request schema.
    """

    change = payload.change
    guards: dict[str, dict | None] = {}

    def resolve(memory_id: str, version: int) -> dict:
        row = get_latest_memory_version(session, memory_id, "active")
        if row is None or row.is_deleted or row.version != version:
            raise StoredMemoryConflict(
                f"Memory '{memory_id}' is unavailable or its active version differs."
            )
        value = memory_snapshot(row)
        if memory_id in guards and guards[memory_id] != value:
            raise StoredMemoryConflict("A memory was referenced with different versions.")
        guards[memory_id] = value
        return value

    if change.operation == "add":
        if get_latest_memory_version(session, change.memory_id, "active") is not None:
            raise StoredMemoryConflict("Add requires an ID with no existing memory history.")
        guards[change.memory_id] = None
    else:
        resolve(change.memory_id, change.expected_version)

    affected = {change.memory_id}
    for ref in change.summary_sources:
        resolve(ref.memory_id, ref.version)
        affected.add(ref.memory_id)

    task_ids = [case.task_id for case in payload.cases]
    if len(set(task_ids)) != len(task_ids):
        raise ValueError("Proposal task IDs must be unique.")

    pairs: list[tuple[TaskRequest, TaskRequest]] = []
    for case in payload.cases:
        refs = {ref.memory_id: ref for ref in case.memories}
        if len(refs) != len(case.memories):
            raise ValueError("Each case must reference a memory at most once.")
        if change.operation != "add" and not preserve_case_context:
            if not affected <= refs.keys():
                raise ValueError("Each case must reference all memories affected by the operation.")
            for memory_id in affected:
                should_be_visible = change.operation != "retrieve"
                if refs[memory_id].visible != should_be_visible:
                    raise ValueError("Retrieve requires a hidden target; other operations require visible targets.")

        visible: list[TaskEvidence] = [
            TaskEvidence(fact.evidence_id, fact.content, fact.kind, subject=fact.subject)
            for fact in case.facts
        ]
        resolved_evidence: dict[str, TaskEvidence] = {}
        for ref in case.memories:
            value = resolve(ref.memory_id, ref.version)
            evidence = _evidence(ref, value)
            resolved_evidence[ref.memory_id] = evidence
            if ref.visible:
                visible.append(evidence)
        # Detect alias collisions even when an item is currently hidden.
        all_ids = [fact.evidence_id for fact in case.facts] + [
            item.evidence_id for item in resolved_evidence.values()
        ]
        if len(all_ids) != len(set(all_ids)):
            raise ValueError("Evidence IDs must be unique, including hidden memories.")
        baseline = TaskRequest(case.task_id, case.question, tuple(visible))

        if change.operation == "add":
            candidate_evidence = visible + [
                TaskEvidence(
                    change.memory_id, change.content, "memory", proposed=True,
                    subject=change.metadata.subject if change.metadata is not None else None,
                )
            ]
        elif change.operation == "retrieve":
            target = resolved_evidence.get(change.memory_id)
            candidate_evidence = visible + (
                [target] if target is not None and not refs[change.memory_id].visible else []
            )
        elif change.operation in {"delete", "filter"}:
            target = resolved_evidence.get(change.memory_id)
            target_id = target.evidence_id if target else None
            candidate_evidence = [item for item in visible if item.evidence_id != target_id]
        else:
            target = resolved_evidence.get(change.memory_id)
            target_id = target.evidence_id if target else None
            removed = {
                resolved_evidence[memory_id].evidence_id
                for memory_id in (affected - {change.memory_id}) & resolved_evidence.keys()
            }
            candidate_evidence = [
                replace(
                    item, content=change.content, source_id=None, version=None, proposed=True,
                    subject=item.subject if change.metadata is None else change.metadata.subject,
                )
                if item.evidence_id == target_id else item
                for item in visible if item.evidence_id not in removed
            ]
        candidate = replace(baseline, evidence=tuple(candidate_evidence))
        pairs.append((baseline, candidate))
    return ResolvedProposal(guards, tuple(pairs))


def _evidence(ref: StoredMemoryReference, value: dict) -> TaskEvidence:
    subject = value.get("metadata", {}).get("subject")
    if subject is not None and ref.subject is not None and subject != ref.subject:
        raise StoredMemoryConflict("Reference subject differs from the stored memory subject.")
    return TaskEvidence(
        evidence_id=ref.evidence_id or ref.memory_id,
        content=value["content"],
        kind="memory",
        subject=subject or ref.subject,
        source_id=value["source"],
        version=value["version"],
    )
