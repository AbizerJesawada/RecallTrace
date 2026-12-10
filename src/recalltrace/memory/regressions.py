"""Reusable, immutable preservation cases captured from reviewed failures.

Cases retain their original context. Only stored reference versions are rebound;
we never inject unrelated summary sources or hand answer keys to the model.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from recalltrace.decision.stored_memory import canonical_json, digest, StoredMemoryConflict
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalTaskCase
from recalltrace.memory.proposal_tables import RegressionMemoryRow, RegressionTestRow
from recalltrace.memory.proposals import (
    ProposalConflictError,
    _atomic,
    _audit,
    _row,
    _verified_documents,
)
from recalltrace.memory.regression_schemas import RegressionCapture, RegressionResponse
from recalltrace.memory.store import get_latest_memory_version
from recalltrace.memory.metadata import read_metadata

if TYPE_CHECKING:
    from recalltrace.memory.regression_lifecycle import RegressionState


REGRESSION_PREFIX = "regression:"
MAX_REGRESSION_CASES = 20
MAX_LIBRARY_CASES = 1000


def failed_case(report: dict) -> bool:
    return (
        report.get("answer_changed") is True
        or report.get("candidate_matches_expected") is False
        or report.get("baseline_matches_expected") is False
        or report.get("candidate_checks", {}).get("status") == "failed"
        or report.get("baseline_checks", {}).get("status") == "failed"
        or report.get("candidate", {}).get("result") is None
        or report.get("baseline", {}).get("result") is None
    )


def _document(
    session: Session,
    row: RegressionTestRow,
    *,
    indexed_ids: set[str] | None = None,
) -> dict:
    if digest(row.document_json) != row.case_hash:
        raise ProposalConflictError("A saved regression failed its integrity check.")
    document = json.loads(row.document_json)
    if document["source_proposal_id"] != row.source_proposal_id or document["source_task_id"] != row.source_task_id:
        raise ProposalConflictError("Regression source lineage differs from its frozen document.")
    actual = (
        indexed_ids
        if indexed_ids is not None
        else set(
            session.scalars(
                select(RegressionMemoryRow.memory_id).where(RegressionMemoryRow.regression_id == row.regression_id)
            )
        )
    )
    expected = {ref["memory_id"] for ref in document["case"]["memories"]}
    if actual != expected:
        raise ProposalConflictError("Regression dependency index failed its integrity check.")
    return document


def _response(
    session: Session,
    row: RegressionTestRow,
    state: RegressionState | None = None,
) -> RegressionResponse:
    from recalltrace.memory.regression_lifecycle import read_state, state_response

    return state_response(row, state or read_state(session, row))


def capture_regression(
    session: Session,
    proposal_id: str,
    payload: RegressionCapture,
    *,
    principal: str = "anonymous",
) -> RegressionResponse:
    with _atomic(session):
        proposal = _row(session, proposal_id)
        snapshot, report = _verified_documents(proposal)
        if payload.task_id.startswith(REGRESSION_PREFIX):
            raise ValueError("Generated regression cases cannot be captured again.")
        case = next((case for case in snapshot["input"]["cases"] if case["task_id"] == payload.task_id), None)
        result = next((item for item in report["reports"] if item["task_id"] == payload.task_id), None)
        if case is None or result is None:
            raise ValueError("The source task must exist in the saved proposal and report.")
        if not failed_case(result):
            raise ValueError("Select a changed, failed, or inconclusive task result.")
        if snapshot.get("checkers", {}).get(payload.task_id):
            raise ValueError("Custom-check cases require a reproducible checker registry before capture.")
        if not case["memories"]:
            raise ValueError("Reusable regressions require at least one stored memory dependency.")
        if session.scalar(select(RegressionTestRow.regression_id).offset(MAX_LIBRARY_CASES - 1).limit(1)):
            raise ProposalConflictError("Regression library is full; no test was saved.")
        existing = session.scalar(
            select(RegressionTestRow.regression_id).where(
                RegressionTestRow.source_proposal_id == proposal_id,
                RegressionTestRow.source_task_id == payload.task_id,
            )
        )
        if existing:
            raise ProposalConflictError("This source task already has a saved regression test.")
        expected = payload.expected.model_dump(mode="json")
        case = ProposalTaskCase.model_validate(
            {
                **case,
                "expected_baseline": expected,
                "expected_candidate": expected,
            }
        ).model_dump(mode="json")
        document = {
            "name": payload.name,
            "reviewer": payload.reviewer,
            "confirmed_principal": principal,
            "reason": payload.reason,
            "source_proposal_id": proposal_id,
            "source_task_id": payload.task_id,
            "source_snapshot_hash": proposal.snapshot_hash,
            "source_report_hash": proposal.report_hash,
            "case": case,
            "memory_subjects": {
                ref["memory_id"]: snapshot["guards"][ref["memory_id"]].get("metadata", {}).get("subject")
                for ref in case["memories"]
            },
        }
        frozen = canonical_json(document)
        row = RegressionTestRow(
            regression_id=str(uuid4()),
            source_proposal_id=proposal_id,
            source_task_id=payload.task_id,
            document_json=frozen,
            case_hash=digest(frozen),
        )
        session.add(row)
        session.flush()
        for memory_id in {ref["memory_id"] for ref in case["memories"]}:
            session.add(RegressionMemoryRow(regression_id=row.regression_id, memory_id=memory_id))
        _audit(
            session,
            proposal,
            "regression_saved",
            payload.reviewer,
            payload.reason,
            {"regression_id": row.regression_id, "case_hash": row.case_hash, "confirmed_principal": principal},
        )
        session.flush()
        response = _response(session, row)
    return response


def _matching_rows(
    session: Session,
    memory_ids: set[str] | None = None,
) -> list[tuple[RegressionTestRow, RegressionState]]:
    # Verify the authoritative library BEFORE filtering. Looking up by an
    # unchecked index first could silently skip a test if an index row is lost.
    rows = session.scalars(
        select(RegressionTestRow)
        .order_by(RegressionTestRow.created_at, RegressionTestRow.regression_id)
        .limit(MAX_LIBRARY_CASES + 1)
        .execution_options(populate_existing=True)
    ).all()
    if len(rows) > MAX_LIBRARY_CASES:
        raise ProposalConflictError("Regression library exceeds the integrity-scan budget; no tests were skipped.")
    indexed: dict[str, set[str]] = {row.regression_id: set() for row in rows}
    if rows:
        memberships = session.execute(
            select(
                RegressionMemoryRow.regression_id,
                RegressionMemoryRow.memory_id,
            ).where(RegressionMemoryRow.regression_id.in_(indexed))
        )
        for regression_id, memory_id in memberships:
            indexed[regression_id].add(memory_id)
    from recalltrace.memory.regression_lifecycle import read_state

    matches = []
    for row in rows:
        state = read_state(session, row, indexed_ids=indexed[row.regression_id])
        if memory_ids is None or indexed[row.regression_id] & memory_ids:
            matches.append((row, state))
    return matches


def list_regressions(
    session: Session,
    *,
    memory_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
) -> list[RegressionResponse]:
    rows = _matching_rows(session, None if memory_id is None else {memory_id})
    responses = [_response(session, row, state) for row, state in rows]
    if status is not None:
        responses = [value for value in responses if value.status == status]
    return responses[offset : offset + limit]


def affected_ids(payload: ProposalCreate) -> set[str]:
    return {payload.change.memory_id} | {ref.memory_id for ref in payload.change.summary_sources}


def _registry_guard(row: RegressionTestRow, state: RegressionState) -> dict:
    return {
        "regression_id": row.regression_id,
        "case_hash": state.case_hash,
        "revision": state.revision,
        "status": state.status,
        "lifecycle_hash": state.lifecycle_hash,
    }


def _inference_guard(entry: dict) -> dict:
    return {
        "regression_id": entry["regression_id"],
        "case_hash": entry["case_hash"],
        "task_id": REGRESSION_PREFIX + entry["regression_id"],
        "revision": entry["revision"],
        "lifecycle_hash": entry["lifecycle_hash"],
    }


def _registry_and_guards(
    session: Session,
    payload: ProposalCreate,
) -> tuple[list[tuple[RegressionTestRow, RegressionState]], list[dict], list[dict]]:
    rows = _matching_rows(session, affected_ids(payload))
    registry = [_registry_guard(row, state) for row, state in rows]
    active = [entry for entry in registry if entry["status"] == "active"]
    if len(active) > MAX_REGRESSION_CASES:
        raise ProposalConflictError("Regression suite exceeds the 20-case inference budget; no tests were skipped.")
    return rows, registry, [_inference_guard(entry) for entry in active]


def regression_registry_guards(session: Session, payload: ProposalCreate) -> list[dict]:
    """Guard every relevant root, including retired ones; prevent active-set ABA."""
    return _registry_and_guards(session, payload)[1]


def regression_guards(session: Session, payload: ProposalCreate) -> list[dict]:
    return _registry_and_guards(session, payload)[2]


def assert_regression_guards(
    session: Session,
    payload: ProposalCreate,
    expected: list[dict],
    expected_registry: list[dict] | None = None,
) -> None:
    _rows, registry, guards = _registry_and_guards(session, payload)
    if (
        (expected_registry is None and registry)
        or (expected_registry is not None and registry != expected_registry)
        or guards != expected
    ):
        raise ProposalConflictError("Relevant regression tests changed; create and test a fresh proposal.")


def resolve_regression_cases(
    session: Session,
    payload: ProposalCreate,
) -> tuple[list[ProposalTaskCase], list[dict]]:
    rows, _registry, guards = _registry_and_guards(session, payload)
    active = [(row, state) for row, state in rows if state.status == "active"]
    cases = []
    for (row, state), guard in zip(active, guards):
        if state.revision != guard["revision"] or state.lifecycle_hash != guard["lifecycle_hash"]:
            raise ProposalConflictError("Regression revision changed while resolving; create a fresh proposal.")
        document = state.document
        original = document["case"]
        refs = []
        for ref in original["memories"]:
            current = get_latest_memory_version(session, ref["memory_id"], "active")
            if current is None or current.is_deleted:
                raise StoredMemoryConflict("A regression dependency is unavailable; restore it before retesting.")
            subject = document["memory_subjects"][ref["memory_id"]]
            if read_metadata(current).subject != subject or (
                payload.change.memory_id == ref["memory_id"]
                and payload.change.metadata is not None
                and payload.change.metadata.subject != subject
            ):
                raise StoredMemoryConflict("Regression memory subject changed; reconfirmation is required.")
            refs.append({**ref, "version": current.version})
        cases.append(
            ProposalTaskCase.model_validate(
                {
                    **original,
                    "task_id": guard["task_id"],
                    "memories": refs,
                }
            )
        )
    return cases, guards
