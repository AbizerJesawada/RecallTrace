"""Persisted previews and atomic human decisions for the local SQLite store."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict
import json
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from recalltrace.decision.stored_memory import (
    StoredMemoryConflict, assert_current_snapshots, canonical_json, digest,
    memory_snapshot, resolve_proposal, ResolvedProposal,
)
from recalltrace.decision.task_checks import TaskCheck
from recalltrace.decision.task_preservation import (
    ExpectedTaskAnswer, _attempt, compare_task_attempts,
)
from recalltrace.decision.task_provider import TaskProvider
from recalltrace.decision.task_models import TaskStatus
from recalltrace.decision.task_review import TaskReview, review_task_reports
from recalltrace.memory.proposal_schemas import (
    ProposalAnswerKey, ProposalCreate, ProposalDecision, ProposalResponse,
)
from recalltrace.memory.proposal_tables import MemoryProposalAuditRow, MemoryProposalRow
from recalltrace.memory.table import MemoryVersionRow
from recalltrace.memory.metadata import metadata_json
from recalltrace.reliability.storage import MemoryStorageUnavailableError


class ProposalNotFoundError(LookupError):
    pass


class ProposalConflictError(ValueError):
    pass


def _release_reads(session: Session) -> None:
    if session.new or session.dirty or session.deleted:
        raise ValueError("Proposal operations require a session with no pending writes.")
    if session.in_transaction():
        session.rollback()


@contextmanager
def _atomic(session: Session) -> Iterator[None]:
    """Serialize SQLite writers before reading versions or lifecycle state."""

    _release_reads(session)
    try:
        if session.get_bind().dialect.name != "sqlite":
            raise ValueError("The proposal workflow currently requires SQLite.")
        session.execute(text("BEGIN IMMEDIATE"))
        yield
        session.flush()
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise ProposalConflictError("A concurrent write conflicts with this decision.") from error
    except SQLAlchemyError as error:
        session.rollback()
        raise MemoryStorageUnavailableError("Proposal storage is temporarily unavailable.") from error
    except Exception:
        session.rollback()
        raise


def _row(session: Session, proposal_id: str) -> MemoryProposalRow:
    row = session.scalar(
        select(MemoryProposalRow)
        .where(MemoryProposalRow.proposal_id == proposal_id)
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise ProposalNotFoundError("Memory proposal was not found.")
    return row


def _key(value: ProposalAnswerKey | None) -> ExpectedTaskAnswer | None:
    if value is None:
        return None
    return ExpectedTaskAnswer(
        value.status, value.answer,
        None if value.missing_information is None else tuple(value.missing_information),
    )


def _configuration(provider: TaskProvider) -> dict:
    describe = getattr(provider, "describe_configuration", None)
    if callable(describe):
        value = describe()
    else:
        value = {
            "provider_class": f"{type(provider).__module__}.{type(provider).__qualname__}",
            "model": getattr(provider, "model", None),
            "checkpoint_digest": None,
            "configuration_complete": False,
        }
    # Reject unserializable configuration before inference; no caller model labels.
    return json.loads(canonical_json(value))


def _audit(
    session: Session, row: MemoryProposalRow, action: str,
    actor: str, reason: str, changes: dict | None = None,
) -> None:
    session.add(MemoryProposalAuditRow(
        proposal_id=row.proposal_id, action=action, actor=actor, reason=reason,
        version_changes_json=canonical_json(changes or {}),
    ))


def _decision_reason(decision: ProposalDecision) -> str:
    # Store optional structured feedback in the existing immutable audit text;
    # legacy decisions remain plain text and require no database migration.
    if decision.feedback_category is None:
        return decision.reason
    return canonical_json({
        "format": "recalltrace-review-feedback-v1",
        "reason": decision.reason, "category": decision.feedback_category,
    })


def _read_feedback(reason: str) -> tuple[str, str | None]:
    try:
        value = json.loads(reason)
    except (ValueError, TypeError):
        return reason, None
    if (isinstance(value, dict)
            and value.get("format") == "recalltrace-review-feedback-v1"
            and isinstance(value.get("reason"), str)
            and isinstance(value.get("category"), str)):
        return value["reason"], value["category"]
    return reason, None


def create_proposal(
    session: Session, *, payload: ProposalCreate, provider: TaskProvider,
    checks_by_task: Mapping[str, Sequence[TaskCheck]] | None = None,
) -> ProposalResponse:
    """Three independent model attempts per case; no active memory writes."""

    from recalltrace.memory.regressions import (
        REGRESSION_PREFIX, assert_regression_guards, resolve_regression_cases,
        regression_registry_guards,
    )

    _release_reads(session)
    if any(case.task_id.startswith(REGRESSION_PREFIX) for case in payload.cases):
        raise ValueError("The regression: task namespace is reserved for saved tests.")
    resolved = resolve_proposal(session, payload)
    registry_guards = regression_registry_guards(session, payload)
    regression_cases, regression_guards = resolve_regression_cases(session, payload)
    if len(payload.cases) + len(regression_cases) > 20:
        raise ProposalConflictError("Combined proposal and regression cases exceed the 20-case budget; no tests were skipped.")
    if regression_cases:
        replay = resolve_proposal(
            session, payload.model_copy(update={"cases": regression_cases}),
            preserve_case_context=True,
        )
        for memory_id in resolved.guards.keys() & replay.guards.keys():
            if resolved.guards[memory_id] != replay.guards[memory_id]:
                raise StoredMemoryConflict("Memory changed while resolving regression dependencies.")
        resolved = ResolvedProposal(
            {**resolved.guards, **replay.guards}, resolved.pairs + replay.pairs,
        )
        payload = payload.model_copy(update={"cases": payload.cases + regression_cases})
    frozen_payload = payload.model_dump(mode="json")
    _release_reads(session)  # Never hold a database transaction during inference.
    configuration = _configuration(provider)
    checks_by_task = checks_by_task or {}
    inference_started = perf_counter()
    snapshot = {
        "schema_version": 3,
        "regressions": regression_guards,
        "regression_registry": registry_guards,
        "regression_context_policy": "original_context_current_versions_intersecting_mutations",
        "input": frozen_payload,
        "guards": resolved.guards,
        "tasks": [
            {"baseline": asdict(before), "candidate": asdict(after)}
            for before, after in resolved.pairs
        ],
        "provider_configuration": configuration,
        "checkers": {
            task_id: [f"{type(check).__module__}.{type(check).__qualname__}" for check in checks]
            for task_id, checks in checks_by_task.items()
        },
        "provenance": {
            "stored_memories": "verified_database_version",
            "facts_and_answer_keys": "caller_supplied",
            "external_source_authenticity_verified": False,
        },
        "context_only": payload.change.operation in {"retrieve", "filter"},
    }
    reports = []
    controls = []
    attempt_metrics = []
    for case, (before, after) in zip(payload.cases, resolved.pairs):
        if perf_counter() - inference_started > 120:
            raise ValueError("Proposal inference budget exceeded; no report was saved.")
        case_metrics = {}
        def timed_attempt(name, request):
            started = perf_counter()
            attempt = _attempt(request, provider)
            case_metrics[name] = {
                "elapsed_seconds": perf_counter() - started,
                "usage": getattr(provider, "last_usage", None),
                "succeeded": attempt.result is not None,
            }
            return attempt
        baseline = timed_attempt("baseline", before)
        candidate = timed_attempt("candidate", after)
        control = timed_attempt("no_change_control", before)
        attempt_metrics.append(case_metrics)
        checks = checks_by_task.get(case.task_id, ())
        reports.append(compare_task_attempts(
            request=before, candidate_request=after,
            baseline=baseline, candidate=candidate,
            expected_baseline=_key(case.expected_baseline),
            expected_candidate=_key(case.expected_candidate), checks=checks,
        ))
        controls.append(compare_task_attempts(
            request=before, candidate_request=before,
            baseline=baseline, candidate=control,
            expected_baseline=_key(case.expected_baseline),
            expected_candidate=_key(case.expected_baseline), checks=checks,
        ))
    review = review_task_reports(tuple(reports))
    control_review = review_task_reports(tuple(controls))
    variation = [f"{report.task_id}: unchanged-input control varied."
                 for report in controls if report.answer_changed is True]
    if control_review.status != "ready_for_review":
        variation.extend(f"No-change control: {reason}" for reason in control_review.reasons)
    final_configuration = _configuration(provider)
    if final_configuration != configuration:
        variation.append("Provider configuration changed while testing.")
    if variation:
        review = TaskReview(
            "harmful" if review.status == "harmful" else "inconclusive",
            review.reasons + tuple(variation),
        )
    report = {
        "report_id": str(uuid4()),
        "reports": [asdict(value) for value in reports],
        "no_change_controls": [asdict(value) for value in controls],
        "review": asdict(review),
        "provider_configuration_after": final_configuration,
        "active_memory_writes": 0,
        "attempt_metrics": attempt_metrics,
        "inference_elapsed_seconds": perf_counter() - inference_started,
        "reported_model_cost": None,
        "laya_authorizes_application": False,
        "memory_signals": [
            {
                "task_id": case.task_id,
                "lost_ability_to_answer": (
                    None if result.baseline.result is None or result.candidate.result is None
                    else result.baseline.result.status == TaskStatus.ANSWERED
                    and result.candidate.result.status == TaskStatus.NEEDS_INFORMATION
                ),
                "target_cited_after": (
                    None if result.candidate.result is None else (
                        next((ref.evidence_id or ref.memory_id for ref in case.memories
                              if ref.memory_id == payload.change.memory_id), payload.change.memory_id)
                        in result.candidate.result.used_evidence_ids
                    )
                ),
            }
            for case, result in zip(payload.cases, reports)
        ],
    }
    snapshot_json = canonical_json(snapshot)
    report_json = canonical_json(report)
    proposal_id = str(uuid4())
    with _atomic(session):
        assert_current_snapshots(session, resolved.guards)
        assert_regression_guards(session, payload, regression_guards, registry_guards)
        row = MemoryProposalRow(
            proposal_id=proposal_id, status="pending", operation=payload.change.operation,
            author=payload.author, snapshot_json=snapshot_json, report_json=report_json,
            snapshot_hash=digest(snapshot_json), report_hash=digest(report_json),
            applied_json="{}", rollback_json="{}",
        )
        session.add(row)
        session.flush()
        _audit(session, row, "previewed", payload.author, "Saved frozen inputs and test results.")
    return get_proposal(session, proposal_id)


def get_proposal(session: Session, proposal_id: str) -> ProposalResponse:
    row = _row(session, proposal_id)
    audit_rows = session.scalars(
        select(MemoryProposalAuditRow)
        .where(MemoryProposalAuditRow.proposal_id == proposal_id)
        .order_by(MemoryProposalAuditRow.id)
    ).all()
    return ProposalResponse(
        proposal_id=row.proposal_id, status=row.status, operation=row.operation,
        author=row.author, created_at=row.created_at,
        snapshot=json.loads(row.snapshot_json), report=json.loads(row.report_json),
        snapshot_hash=row.snapshot_hash, report_hash=row.report_hash,
        applied_versions=json.loads(row.applied_json),
        rollback_versions=json.loads(row.rollback_json),
        audit=[{
            "id": event.id, "action": event.action, "actor": event.actor,
            "reason": _read_feedback(event.reason)[0], "created_at": event.created_at,
            "feedback_category": _read_feedback(event.reason)[1],
            "version_changes": json.loads(event.version_changes_json),
        } for event in audit_rows],
    )


def list_proposals(
    session: Session, *, status: str | None = None, limit: int = 50, offset: int = 0,
) -> list[ProposalResponse]:
    query = select(MemoryProposalRow.proposal_id).order_by(
        MemoryProposalRow.created_at.desc(), MemoryProposalRow.proposal_id
    )
    if status is not None:
        query = query.where(MemoryProposalRow.status == status)
    ids = list(session.scalars(query.limit(limit).offset(offset)))
    return [get_proposal(session, proposal_id) for proposal_id in ids]


def _verified_documents(row: MemoryProposalRow) -> tuple[dict, dict]:
    if digest(row.snapshot_json) != row.snapshot_hash or digest(row.report_json) != row.report_hash:
        raise ProposalConflictError("Saved test inputs or results failed their integrity check.")
    return json.loads(row.snapshot_json), json.loads(row.report_json)


def _append_version(
    session: Session, *, memory_id: str, previous: dict | None,
    content: str, memory_type: str, source: str, deleted: bool,
    metadata: dict | None = None,
) -> dict:
    row = MemoryVersionRow(
        memory_id=memory_id, branch="active",
        version=1 if previous is None else previous["version"] + 1,
        parent_id=None if previous is None else previous["row_id"],
        content=content, memory_type=memory_type, source=source,
        operation="delete" if deleted else "add" if previous is None else "update",
        is_deleted=deleted,
        metadata_json=metadata_json(metadata if metadata is not None else
                                    {} if previous is None else previous.get("metadata", {})),
    )
    session.add(row)
    session.flush()
    return memory_snapshot(row)


def approve_proposal(
    session: Session, proposal_id: str, decision: ProposalDecision,
) -> ProposalResponse:
    with _atomic(session):
        row = _row(session, proposal_id)
        if row.status == "approved":
            pass  # Idempotent replay; never write another version or audit event.
        elif row.status != "pending":
            raise ProposalConflictError("Only a pending proposal can be approved.")
        else:
            snapshot, report = _verified_documents(row)
            if report["review"]["status"] != "ready_for_review":
                raise ProposalConflictError("Harmful or inconclusive reports cannot be applied.")
            assert_current_snapshots(session, snapshot["guards"])
            from recalltrace.memory.regressions import assert_regression_guards
            assert_regression_guards(
                session, ProposalCreate.model_validate(snapshot["input"]),
                snapshot.get("regressions", []), snapshot.get("regression_registry"),
            )
            change = snapshot["input"]["change"]
            applied = {}
            if not snapshot["context_only"]:
                target = change["memory_id"]
                before = snapshot["guards"][target]
                applied[target] = _append_version(
                    session, memory_id=target, previous=before,
                    content=before["content"] if change["operation"] == "delete" else change["content"],
                    memory_type=change["memory_type"] or before["memory_type"],
                    source=change["source"], deleted=change["operation"] == "delete",
                    metadata=change.get("metadata"),
                )
                for ref in change["summary_sources"]:
                    memory_id = ref["memory_id"]
                    original = snapshot["guards"][memory_id]
                    applied[memory_id] = _append_version(
                        session, memory_id=memory_id, previous=original,
                        content=original["content"], memory_type=original["memory_type"],
                        source=change["source"], deleted=True,
                    )
            row.applied_json = canonical_json(applied)
            row.status = "approved"
            versions = {key: value["version"] for key, value in applied.items()}
            _audit(session, row, "approved_context" if snapshot["context_only"] else "applied",
                   decision.reviewer, _decision_reason(decision), versions)
    return get_proposal(session, proposal_id)


def reject_proposal(
    session: Session, proposal_id: str, decision: ProposalDecision,
) -> ProposalResponse:
    with _atomic(session):
        row = _row(session, proposal_id)
        if row.status == "rejected":
            pass
        elif row.status != "pending":
            raise ProposalConflictError("Only a pending proposal can be rejected.")
        else:
            row.status = "rejected"
            _audit(session, row, "rejected", decision.reviewer, _decision_reason(decision))
    return get_proposal(session, proposal_id)


def rollback_proposal(
    session: Session, proposal_id: str, decision: ProposalDecision,
) -> ProposalResponse:
    with _atomic(session):
        row = _row(session, proposal_id)
        if row.status == "rolled_back":
            pass
        elif row.status != "approved":
            raise ProposalConflictError("Only an approved proposal can be rolled back.")
        else:
            snapshot, _report = _verified_documents(row)
            applied = json.loads(row.applied_json)
            assert_current_snapshots(session, applied)
            restored = {}
            for memory_id, current in applied.items():
                original = snapshot["guards"][memory_id]
                # Undoing an add creates a tombstone; undoing delete restores content.
                restored[memory_id] = _append_version(
                    session, memory_id=memory_id, previous=current,
                    content=current["content"] if original is None else original["content"],
                    memory_type=current["memory_type"] if original is None else original["memory_type"],
                    source=current["source"] if original is None else original["source"],
                    deleted=original is None or original["is_deleted"],
                    metadata={} if original is None else original.get("metadata", {}),
                )
            row.rollback_json = canonical_json(restored)
            row.status = "rolled_back"
            _audit(session, row, "rolled_back", decision.reviewer, _decision_reason(decision),
                   {key: value["version"] for key, value in restored.items()})
    return get_proposal(session, proposal_id)
