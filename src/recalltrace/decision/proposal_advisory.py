"""Read-only advisory over a saved report; never re-run the task provider."""

from dataclasses import asdict
import json

from recalltrace.decision.laya_review import (
    LayaReviewAdvisor, LayaReviewAttempt, effective_review_priority,
)
from recalltrace.decision.task_review import TaskReview
from recalltrace.memory.proposal_schemas import ProposalResponse


def review_saved_proposal(
    proposal: ProposalResponse, advisor: LayaReviewAdvisor | None,
) -> dict:
    reports = proposal.report["reports"]
    state = {
        "case_count": len(reports),
        "changed_answer_count": sum(item["answer_changed"] is True for item in reports),
        "failed_attempt_count": sum(
            item[side]["result"] is None for item in reports for side in ("baseline", "candidate")
        ),
        "introduced_wrong_answer_count": sum(item["introduced_wrong_answer"] is True for item in reports),
        "candidate_check_failure_count": sum(item["candidate_checks"]["status"] == "failed" for item in reports),
        "unknown_correctness_count": sum(item["correctness_unknown"] for item in reports),
        "warning_kinds": sorted({
            warning["kind"] for item in reports
            for side in ("baseline_evidence", "candidate_evidence")
            for warning in item[side]["warnings"]
        }),
        "saved_review_gate": proposal.report.get("review", {}).get("status"),
    }
    if advisor is None:
        attempt = LayaReviewAttempt(None, "Local Laya review is not configured.", False)
    else:
        try:
            attempt = LayaReviewAttempt(advisor.assess_state(json.dumps(state, sort_keys=True)), None, True)
        except Exception:
            attempt = LayaReviewAttempt(None, "Local Laya review failed.", False)
    review = TaskReview(**proposal.report["review"])
    return {
        "proposal_id": proposal.proposal_id, "report_hash": proposal.report_hash,
        "laya": asdict(attempt),
        "effective_review_priority": effective_review_priority(review, attempt),
        "authorizes_application": False,
        "limitations": "Experimental advisory; confidence is uncalibrated. Not saved or used for approval.",
    }
