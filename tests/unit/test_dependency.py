"""Tests for the causal memory-ablation dependency map."""

from recalltrace.decision.dependency import analyze_dependencies, summarize_dependencies
from recalltrace.decision.task_models import TaskEvidence, TaskResult, TaskStatus


def evidence(*ids: str) -> tuple[TaskEvidence, ...]:
    return tuple(TaskEvidence(item, f"content for {item}", "memory") for item in ids)


def oracle(required: set[str]):
    """Answer only when every required note is present."""

    def evaluate(subset: tuple[TaskEvidence, ...]) -> TaskResult:
        present = {item.evidence_id for item in subset}
        if required <= present:
            return TaskResult("t", TaskStatus.ANSWERED, "answer", "all required present",
                              tuple(sorted(present)), (), "fake")
        return TaskResult("t", TaskStatus.NEEDS_INFORMATION, None, "missing a required note",
                          (), ("required",), "fake")

    return evaluate


def test_two_required_notes_are_load_bearing_and_noise_is_redundant():
    result = analyze_dependencies(
        "two-facts", evidence("a", "b", "noise"), oracle({"a", "b"})
    )
    assert result.load_bearing == ("a", "b")
    assert result.redundant == ("noise",)
    assert result.minimal_supporting_sets == (("a", "b"),)
    assert result.sufficient_alone == ()
    assert result.fragility == 2 / 3
    assert result.baseline == ("answered", "answer")


def test_a_single_note_can_be_sufficient_alone():
    result = analyze_dependencies("one-fact", evidence("a", "noise"), oracle({"a"}))
    assert result.load_bearing == ("a",)
    assert result.redundant == ("noise",)
    assert result.sufficient_alone == ("a",)
    assert result.minimal_supporting_sets == (("a",),)
    assert result.fragility == 0.5


def test_abstention_does_not_depend_on_retrieved_noise():
    # Baseline is "needs information" and stays so with no evidence at all.
    result = analyze_dependencies("abstain", evidence("noise"), oracle({"never"}))
    assert result.load_bearing == ()
    assert result.redundant == ("noise",)
    assert result.minimal_supporting_sets == ((),)
    assert result.fragility == 0.0


def test_empty_evidence_is_handled():
    result = analyze_dependencies("empty", evidence(), oracle({"a"}))
    assert result.evidence_ids == ()
    assert result.minimal_supporting_sets == ((),)
    assert result.fragility == 0.0


def test_combination_budget_is_reported_when_truncated():
    result = analyze_dependencies(
        "budget", evidence("a", "b", "c", "d"), oracle({"a", "b"}), max_combinations=5
    )
    assert result.truncated is True
    assert result.minimal_supporting_sets == ()
    # baseline + four single ablations + the empty-set probe
    assert result.combinations_evaluated == 6


def test_summary_inverts_load_bearing_notes_into_a_blast_radius():
    first = analyze_dependencies("case-1", evidence("a", "b"), oracle({"a", "b"}))
    second = analyze_dependencies("case-2", evidence("a", "noise"), oracle({"a"}))
    summary = summarize_dependencies([first, second])
    assert summary["cases_analyzed"] == 2
    assert summary["blast_radius"] == {"a": ["case-1", "case-2"], "b": ["case-1"]}
    assert summary["load_bearing_notes"] == 3
    assert summary["redundant_notes"] == 1
    assert summary["fragile_case_ids"] == ["case-1"]
