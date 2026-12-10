"""Append-only retirement/reconfirmation, with compare-and-swap human review.

The capture is revision 1. Later events never overwrite it or an earlier key.
Hashes detect accidental corruption; they are not signatures against a host owner.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from recalltrace.decision.stored_memory import canonical_json, digest, memory_snapshot, StoredMemoryConflict
from recalltrace.memory.proposal_schemas import ProposalTaskCase
from recalltrace.memory.proposal_tables import RegressionLifecycleRow, RegressionTestRow, MemoryProposalAuditRow
from recalltrace.memory.proposals import ProposalConflictError, ProposalNotFoundError, _atomic, _audit, _row
from recalltrace.memory.regression_schemas import (
    RegressionDetail,
    RegressionHistoryEntry,
    RegressionReconfirm,
    RegressionResponse,
    RegressionRetire,
)
from recalltrace.memory.regressions import _document
from recalltrace.memory.store import get_latest_memory_version


MAX_LIFECYCLE_EVENTS = 100


@dataclass(frozen=True)
class RegressionState:
    document: dict
    case_hash: str
    revision: int
    status: Literal["active", "retired"]
    lifecycle_hash: str
    history: tuple[dict, ...]


def _fixed_case(case: dict) -> dict:
    """Only expected keys, stored versions and stored subjects may be reconfirmed."""
    return {
        **{
            key: value
            for key, value in case.items()
            if key not in {"expected_baseline", "expected_candidate", "memories"}
        },
        "memories": [
            {key: value for key, value in ref.items() if key not in {"version", "subject"}} for ref in case["memories"]
        ],
    }


def _history(
    document,
    *,
    revision,
    status,
    action,
    created_at,
    case_hash,
    lifecycle_hash,
    reviewer=None,
    reason=None,
    principal=None,
    snapshots=None,
):
    return {
        "revision": revision,
        "status": status,
        "action": action,
        "reviewer": reviewer if reviewer is not None else document["reviewer"],
        "reason": reason if reason is not None else document["reason"],
        "confirmed_principal": principal if principal is not None else document["confirmed_principal"],
        "created_at": created_at,
        "case_hash": case_hash,
        "lifecycle_hash": lifecycle_hash,
        "case": document["case"],
        "memory_subjects": document["memory_subjects"],
        "dependency_snapshots": snapshots,
    }


def read_state(session: Session, row: RegressionTestRow, *, indexed_ids=None) -> RegressionState:
    base = _document(session, row, indexed_ids=indexed_ids)
    events = session.scalars(
        select(RegressionLifecycleRow)
        .where(RegressionLifecycleRow.regression_id == row.regression_id)
        .order_by(RegressionLifecycleRow.revision)
        .limit(MAX_LIFECYCLE_EVENTS + 1)
        .execution_options(populate_existing=True)
    ).all()
    if len(events) > MAX_LIFECYCLE_EVENTS:
        raise ProposalConflictError("Regression history exceeds its integrity budget; nothing was skipped.")
    document, case_hash, revision, head = base, row.case_hash, 1, row.case_hash
    status: Literal["active", "retired"] = "active"
    history = [
        _history(
            base,
            revision=1,
            status=status,
            action="captured",
            created_at=row.created_at,
            case_hash=case_hash,
            lifecycle_hash=head,
        )
    ]
    try:
        for stored in events:
            if digest(stored.event_json) != stored.event_hash:
                raise ValueError("Event hash mismatch")
            event = json.loads(stored.event_json)
            if (
                stored.revision != revision + 1
                or event["revision"] != stored.revision
                or event["regression_id"] != row.regression_id
                or event["previous_hash"] != head
                or event["schema_version"] != 1
            ):
                raise ValueError("Broken revision chain")
            updated = event["document"]
            updated_hash = digest(canonical_json(updated))
            if updated_hash != event["case_hash"]:
                raise ValueError("Effective document hash mismatch")
            action = event["action"]
            snapshots = event.get("dependency_snapshots")
            if action == "retired":
                if status != "active" or updated != document or snapshots is not None:
                    raise ValueError("Invalid retirement transition")
                status = "retired"
            elif action == "reconfirmed":
                if set(updated) != set(base) or _fixed_case(updated["case"]) != _fixed_case(base["case"]):
                    raise ValueError("Reconfirmation changed the fixed case context")
                for key in (
                    "name",
                    "source_proposal_id",
                    "source_task_id",
                    "source_snapshot_hash",
                    "source_report_hash",
                ):
                    if updated[key] != base[key]:
                        raise ValueError("Reconfirmation changed source lineage")
                case = ProposalTaskCase.model_validate(updated["case"])
                if case.expected_baseline is None or case.expected_baseline != case.expected_candidate:
                    raise ValueError("Reconfirmation must preserve one human key")
                if (
                    case.expected_baseline.author != event["reviewer"]
                    or updated["reviewer"] != event["reviewer"]
                    or updated["reason"] != event["reason"]
                    or updated["confirmed_principal"] != event["confirmed_principal"]
                ):
                    raise ValueError("Reconfirmation attribution differs")
                ids = {ref.memory_id for ref in case.memories}
                if (
                    not isinstance(snapshots, dict)
                    or set(snapshots) != ids
                    or set(updated["memory_subjects"]) != ids
                    or digest(canonical_json(snapshots)) != event["dependencies_hash"]
                ):
                    raise ValueError("Reconfirmation evidence differs")
                for ref in case.memories:
                    snapshot = snapshots[ref.memory_id]
                    subject = snapshot.get("metadata", {}).get("subject") if snapshot else None
                    if (
                        snapshot is None
                        or snapshot["is_deleted"]
                        or snapshot["memory_id"] != ref.memory_id
                        or snapshot["version"] != ref.version
                        or updated["memory_subjects"][ref.memory_id] != subject
                        or ref.subject != subject
                    ):
                        raise ValueError("Reconfirmation did not bind reviewed versions and subjects")
                status = "active"
            else:
                raise ValueError("Unknown lifecycle action")
            if event["status"] != status or not all(
                isinstance(event[key], str) and event[key].strip()
                for key in ("reviewer", "reason", "confirmed_principal", "created_at")
            ):
                raise ValueError("Invalid lifecycle metadata")
            # Validate timestamps and user-facing document shapes before exposing history.
            datetime.fromisoformat(event["created_at"])
            document, case_hash, revision, head = updated, updated_hash, stored.revision, stored.event_hash
            history.append(
                _history(
                    document,
                    revision=revision,
                    status=status,
                    action=action,
                    created_at=event["created_at"],
                    case_hash=case_hash,
                    lifecycle_hash=head,
                    reviewer=event["reviewer"],
                    reason=event["reason"],
                    principal=event["confirmed_principal"],
                    snapshots=snapshots,
                )
            )
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ProposalConflictError("Regression lifecycle history failed its integrity check.") from error
    _verify_audit_history(session, row, history)
    return RegressionState(document, case_hash, revision, status, head, tuple(history))


def _verify_audit_history(session: Session, row: RegressionTestRow, history: list[dict]) -> None:
    """A valid prefix alone cannot detect suffix loss; compare independent audit rows."""
    audits = session.scalars(
        select(MemoryProposalAuditRow)
        .where(
            MemoryProposalAuditRow.proposal_id == row.source_proposal_id,
            MemoryProposalAuditRow.action.in_(["regression_retired", "regression_reconfirmed"]),
        )
        .order_by(MemoryProposalAuditRow.id)
        .execution_options(populate_existing=True)
    ).all()
    matching = []
    try:
        for audit in audits:
            changes = json.loads(audit.version_changes_json)
            if not isinstance(changes, dict):
                raise ValueError("Invalid lifecycle audit metadata")
            if changes.get("regression_id") == row.regression_id:
                matching.append((audit, changes))
        if len(matching) != len(history) - 1:
            raise ValueError("Lifecycle history and audit counts differ")
        for (audit, changes), entry in zip(matching, history[1:]):
            if (
                audit.action != "regression_" + entry["action"]
                or audit.actor != entry["reviewer"]
                or audit.reason != entry["reason"]
                or changes.get("revision") != entry["revision"]
                or changes.get("case_hash") != entry["case_hash"]
                or changes.get("lifecycle_hash") != entry["lifecycle_hash"]
                or changes.get("confirmed_principal") != entry["confirmed_principal"]
            ):
                raise ValueError("Lifecycle history and independent audit differ")
    except (TypeError, ValueError, KeyError) as error:
        raise ProposalConflictError("Regression lifecycle audit failed its integrity check.") from error


def state_response(row: RegressionTestRow, state: RegressionState) -> RegressionResponse:
    return RegressionResponse(
        regression_id=row.regression_id,
        case_hash=state.case_hash,
        created_at=row.created_at,
        status=state.status,
        revision=state.revision,
        lifecycle_hash=state.lifecycle_hash,
        **state.document,
    )


def _regression_row(session: Session, regression_id: str) -> RegressionTestRow:
    row = session.scalar(
        select(RegressionTestRow)
        .where(RegressionTestRow.regression_id == regression_id)
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise ProposalNotFoundError("Regression test was not found.")
    return row


def current_memories(session: Session, document: dict) -> dict:
    return {
        ref["memory_id"]: memory_snapshot(get_latest_memory_version(session, ref["memory_id"], "active"))
        for ref in document["case"]["memories"]
    }


def get_regression_detail(session: Session, regression_id: str) -> RegressionDetail:
    row = _regression_row(session, regression_id)
    state = read_state(session, row)
    current = current_memories(session, state.document)
    return RegressionDetail(
        test=state_response(row, state),
        history=[RegressionHistoryEntry.model_validate(entry) for entry in state.history],
        current_memories=current,
        dependencies_hash=digest(canonical_json(current)),
    )


def _check_review(state: RegressionState, payload: RegressionRetire) -> None:
    if state.revision != payload.expected_revision or state.case_hash != payload.expected_case_hash:
        raise ProposalConflictError("Regression revision changed; reload its history before reviewing again.")
    if len(state.history) - 1 >= MAX_LIFECYCLE_EVENTS:
        raise ProposalConflictError("Regression history is full; no event was saved or removed.")


def _append_event(session, row, state, payload, principal, action, document, snapshots=None):
    event = {
        "schema_version": 1,
        "regression_id": row.regression_id,
        "revision": state.revision + 1,
        "previous_hash": state.lifecycle_hash,
        "action": action,
        "status": "retired" if action == "retired" else "active",
        "reviewer": payload.reviewer,
        "reason": payload.reason,
        "confirmed_principal": principal,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "document": document,
        "case_hash": digest(canonical_json(document)),
        "dependency_snapshots": snapshots,
        "dependencies_hash": None if snapshots is None else digest(canonical_json(snapshots)),
    }
    frozen = canonical_json(event)
    event_hash = digest(frozen)
    session.add(
        RegressionLifecycleRow(
            regression_id=row.regression_id,
            revision=event["revision"],
            event_json=frozen,
            event_hash=event_hash,
        )
    )
    _audit(
        session,
        _row(session, row.source_proposal_id),
        "regression_" + action,
        payload.reviewer,
        payload.reason,
        {
            "regression_id": row.regression_id,
            "revision": event["revision"],
            "case_hash": event["case_hash"],
            "lifecycle_hash": event_hash,
            "confirmed_principal": principal,
        },
    )
    session.flush()


def retire_regression(
    session: Session,
    regression_id: str,
    payload: RegressionRetire,
    *,
    principal: str = "anonymous",
) -> RegressionDetail:
    with _atomic(session):
        row = _regression_row(session, regression_id)
        state = read_state(session, row)
        _check_review(state, payload)
        if state.status != "active":
            raise ProposalConflictError("Only an active regression can be retired; reconfirm to reactivate it.")
        _append_event(session, row, state, payload, principal, "retired", state.document)
        result = get_regression_detail(session, regression_id)
    return result


def reconfirm_regression(
    session: Session,
    regression_id: str,
    payload: RegressionReconfirm,
    *,
    principal: str = "anonymous",
) -> RegressionDetail:
    with _atomic(session):
        row = _regression_row(session, regression_id)
        state = read_state(session, row)
        _check_review(state, payload)
        snapshots = current_memories(session, state.document)
        if digest(canonical_json(snapshots)) != payload.expected_dependencies_hash:
            raise ProposalConflictError(
                "Reviewed memory dependencies changed; reload the current evidence before reconfirming."
            )
        if any(value is None or value["is_deleted"] for value in snapshots.values()):
            raise StoredMemoryConflict(
                "Reconfirmation requires all dependencies to be active; restore missing memories first."
            )
        expected = payload.expected.model_dump(mode="json")
        subjects = {memory_id: value.get("metadata", {}).get("subject") for memory_id, value in snapshots.items()}
        case = ProposalTaskCase.model_validate(
            {
                **state.document["case"],
                "expected_baseline": expected,
                "expected_candidate": expected,
                "memories": [
                    {**ref, "version": snapshots[ref["memory_id"]]["version"], "subject": subjects[ref["memory_id"]]}
                    for ref in state.document["case"]["memories"]
                ],
            }
        ).model_dump(mode="json")
        document = {
            **state.document,
            "reviewer": payload.reviewer,
            "reason": payload.reason,
            "confirmed_principal": principal,
            "case": case,
            "memory_subjects": subjects,
        }
        _append_event(session, row, state, payload, principal, "reconfirmed", document, snapshots)
        result = get_regression_detail(session, regression_id)
    return result
