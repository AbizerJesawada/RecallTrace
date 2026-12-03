"""Synthetic, labelled retrieval and answer-path evaluation; no project DB writes."""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.decision.dependency import DependencyMap, analyze_dependencies, summarize_dependencies
from recalltrace.decision.memory_agent import AgentAction, AgentRequest, OllamaPlanner, run_memory_agent
from recalltrace.decision.ollama_task_provider import OllamaTaskProvider
from recalltrace.decision.task_models import TaskEvidence, TaskRequest, TaskResult, TaskStatus
from recalltrace.memory.retrieval import RetrievalRequest, labelled_retrieval_scores, retrieve_context
from recalltrace.memory.store import add_memory
from recalltrace.memory.table import MemoryVersionRow  # noqa: F401 - registers table


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MemoryFixture(FixtureModel):
    id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    fact_key: str = Field(min_length=1)
    content: str = Field(min_length=1)
    source: str = Field(min_length=1)
    valid_from: date | None = None
    valid_to: date | None = None
    source_available: bool = True


class CaseFixture(FixtureModel):
    id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    query: str = Field(min_length=1)
    as_of: date
    relevant_ids: list[str]
    answer: str | None

    @model_validator(mode="after")
    def key_is_consistent(self):
        if bool(self.relevant_ids) != (self.answer is not None):
            raise ValueError("Answer key must agree with labelled relevant IDs")
        if len(self.relevant_ids) != len(set(self.relevant_ids)):
            raise ValueError("Duplicate relevant ID")
        return self


class DomainFixture(FixtureModel):
    domain: str = Field(min_length=1)
    memories: list[MemoryFixture] = Field(min_length=1)
    cases: list[CaseFixture] = Field(min_length=1)


class EvaluationFixture(FixtureModel):
    schema_version: int
    split: str
    label_source: str
    domains: list[DomainFixture] = Field(min_length=2)

    @model_validator(mode="after")
    def check_labels(self):
        if self.schema_version != 1 or self.split not in {"dev", "holdout"}:
            raise ValueError("Evaluation fixture needs version 1 and a recognized split")
        ids = set()
        domains = set()
        for domain in self.domains:
            if domain.domain in domains:
                raise ValueError("Duplicate domain")
            domains.add(domain.domain)
            memory_by_id = {item.id: item for item in domain.memories}
            if len(memory_by_id) != len(domain.memories):
                raise ValueError("Duplicate memory ID")
            for case in domain.cases:
                if case.id in ids:
                    raise ValueError("Duplicate case ID")
                ids.add(case.id)
                for memory_id in case.relevant_ids:
                    item = memory_by_id.get(memory_id)
                    if item is None or item.subject != case.subject:
                        raise ValueError("Relevant ID is absent or belongs to another subject")
                    if item.source_available is False or (
                        item.valid_from and case.as_of < item.valid_from
                    ) or (item.valid_to and case.as_of > item.valid_to):
                        raise ValueError("Label points to unavailable memory")
        return self


def load_fixture(path: Path) -> tuple[EvaluationFixture, str]:
    raw = path.read_bytes()
    return EvaluationFixture.model_validate_json(raw), sha256(raw).hexdigest()


class AvailabilityOracle:
    """Key-aware plumbing control, NOT an independent answering model."""

    def __init__(self, case: CaseFixture):
        self.case = case

    def evaluate(self, request: TaskRequest) -> TaskResult:
        ids = {item.evidence_id for item in request.evidence}
        relevant = set(self.case.relevant_ids)
        if relevant and relevant <= ids:
            return TaskResult(request.task_id, TaskStatus.ANSWERED, self.case.answer,
                              "Synthetic key-aware evidence availability control.",
                              tuple(sorted(relevant)), (), "availability-oracle")
        return TaskResult(request.task_id, TaskStatus.NEEDS_INFORMATION, None,
                          "A labelled required fact is unavailable.", (),
                          ("labelled-required-fact",), "availability-oracle")


class RetrieveThenAnswer:
    """Scripted control; it cannot establish autonomous tool-choice quality."""

    def choose(self, state: dict, remaining_seconds: float) -> AgentAction:
        return AgentAction(tool="answer" if state["observations"] else "retrieve",
                           query=state["question"])


def _score(result: TaskResult | None, case: CaseFixture) -> bool | None:
    if result is None:
        return None
    if case.answer is None:
        return result.status == TaskStatus.NEEDS_INFORMATION
    return (result.status == TaskStatus.ANSWERED and
            result.answer.strip().casefold().rstrip(".") == case.answer.strip().casefold().rstrip("."))


def _token_total(entries) -> int | None:
    """Sum prompt/completion tokens when a provider reported them."""

    values = []
    for entry in entries if isinstance(entries, list) else [entries]:
        if not isinstance(entry, dict):
            continue
        for key in ("prompt_tokens", "completion_tokens"):
            value = entry.get(key)
            if isinstance(value, int):
                values.append(value)
    return sum(values) if values else None


def _sum_optional(values) -> float | int | None:
    present = [value for value in values if isinstance(value, (int, float))]
    return sum(present) if present else None


def _attempt(provider, case: CaseFixture, evidence: tuple[TaskEvidence, ...]) -> dict:
    started = perf_counter()
    try:
        answer = provider.evaluate(TaskRequest(case.id, case.query, evidence))
        return {"status": answer.status.value, "answer": answer.answer,
                "correct": _score(answer, case), "cited_ids": list(answer.used_evidence_ids),
                "missing_information": list(answer.missing_information), "error": None,
                "tokens": _token_total(getattr(provider, "last_usage", {})),
                "elapsed_seconds": round(perf_counter() - started, 4)}
    except Exception as error:
        return {"status": None, "answer": None, "correct": None, "cited_ids": [],
                "missing_information": [], "error": type(error).__name__, "tokens": None,
                "elapsed_seconds": round(perf_counter() - started, 4)}


def evaluate_fixture(path: Path, *, live: bool = False, model: str = "granite4.2:8b",
                     case_limit: int | None = None, retrieval_limit: int = 5,
                     case_ids: set[str] | None = None,
                     allow_holdout: bool = False) -> dict:
    fixture, digest = load_fixture(path)
    if fixture.split == "holdout" and not allow_holdout:
        raise ValueError("Holdout evaluation requires an explicit opt-in")
    if case_limit is not None and case_limit < 1:
        raise ValueError("case_limit must be positive")
    if not 1 <= retrieval_limit <= 20:
        raise ValueError("retrieval_limit must be between 1 and 20")
    known_ids = {case.id for domain in fixture.domains for case in domain.cases}
    if case_ids is not None and (not case_ids or not case_ids <= known_ids):
        raise ValueError("Unknown or empty case selection")
    records, labelled = [], []
    dependency_maps: list[DependencyMap] = []
    for domain in fixture.domains:
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        try:
            with Session(engine, expire_on_commit=False) as session:
                for item in domain.memories:
                    add_memory(session, memory_id=item.id, content=item.content,
                               memory_type="synthetic", source=item.source,
                               metadata={"subject": item.subject, "fact_key": item.fact_key,
                                         "valid_from": item.valid_from, "valid_to": item.valid_to,
                                         "source_available": item.source_available,
                                         "origin": "document"})
                for case in domain.cases:
                    if case_ids is not None and case.id not in case_ids:
                        continue
                    if case_limit is not None and len(records) >= case_limit:
                        break
                    retrieval = retrieve_context(session, RetrievalRequest(
                        query=case.query, subject=case.subject, as_of=case.as_of,
                        limit=retrieval_limit, context_characters=4000))
                    relevant = set(case.relevant_ids)
                    labelled.append((retrieval, relevant))
                    evidence = tuple(TaskEvidence(**item) for item in retrieval["evidence"])
                    provider = OllamaTaskProvider(model=model) if live else AvailabilityOracle(case)
                    # Live ablations would spend unbudgeted model calls, so the
                    # deterministic fake control is the only default analysis.
                    dependency = None
                    if not live:
                        dependency = analyze_dependencies(
                            case.id, evidence,
                            lambda subset: provider.evaluate(TaskRequest(case.id, case.query, subset)),
                        )
                        dependency_maps.append(dependency)
                    no_memory = _attempt(provider, case, ())
                    fixed = _attempt(provider, case, evidence)
                    planner = OllamaPlanner(model) if live else RetrieveThenAnswer()
                    agent = run_memory_agent(session, AgentRequest(
                        question=case.query, subject=case.subject, session_id="synthetic-eval",
                        as_of=case.as_of, maximum_steps=3, maximum_model_calls=4,
                        maximum_seconds=100, model=model, retrieval_limit=retrieval_limit), planner, provider)
                    agent_result = agent["result"]
                    agent_correct = None
                    if agent_result is not None:
                        agent_correct = ((agent_result["status"] == "needs_information")
                                         if case.answer is None else
                                         (agent_result["status"] == "answered" and
                                          (agent_result["answer"] or "").strip().casefold().rstrip(".") ==
                                          case.answer.strip().casefold().rstrip(".")))
                    actual_ids = {item["evidence_id"] for item in retrieval["evidence"]}
                    records.append({"domain": domain.domain, "case_id": case.id,
                                    "expected_status": "answered" if case.answer else "needs_information",
                                    "relevant_ids": sorted(relevant), "retrieved_ids": sorted(actual_ids),
                                    "context_omissions": sorted(relevant - actual_ids),
                                    "irrelevant_ids": sorted(actual_ids - relevant),
                                    "retrieval_trace": retrieval["trace"],
                                    "retrieval_elapsed_seconds": retrieval["elapsed_seconds"],
                                    "dependencies": dependency.as_dict() if dependency else None,
                                    "no_memory": no_memory, "fixed_retrieval": fixed,
                                    "agent_selected": {"status": agent_result["status"] if agent_result else None,
                                                       "answer": agent_result["answer"] if agent_result else None,
                                                       "correct": agent_correct, "error": agent["error"],
                                                       "tools": [event["tool"] for event in agent["trace"]],
                                                       "model_calls": agent["model_calls"],
                                                       "planner_tokens": _token_total(agent["planner_usage"]),
                                                       "answer_tokens": _token_total(agent["answer_usage"]),
                                                       "elapsed_seconds": round(agent["elapsed_seconds"], 4),
                                                       "active_memory_writes": agent["active_memory_writes"]}})
        finally:
            engine.dispose()
    scores = labelled_retrieval_scores(labelled)
    usage = {
        "agent": {
            "elapsed_seconds": round(sum(record["agent_selected"]["elapsed_seconds"] for record in records), 4),
            "model_calls": sum(record["agent_selected"]["model_calls"] for record in records),
            "planner_tokens": _sum_optional(record["agent_selected"]["planner_tokens"] for record in records),
            "answer_tokens": _sum_optional(record["agent_selected"]["answer_tokens"] for record in records),
        },
        "fixed_retrieval": {
            "elapsed_seconds": round(sum(record["fixed_retrieval"]["elapsed_seconds"] for record in records), 4),
            "tokens": _sum_optional(record["fixed_retrieval"]["tokens"] for record in records),
        },
        "note": "Fake-control token counts are None because the availability oracle makes no model call.",
    }
    return {"dataset": str(path), "dataset_sha256": digest, "split": fixture.split,
            "domains": sorted({record["domain"] for record in records}),
            "case_count": len(records), "retrieval": scores,
            "paths": {path_name: {"correct": sum(record[path_name]["correct"] is True for record in records),
                                  "incorrect": sum(record[path_name]["correct"] is False for record in records),
                                  "failed": sum(record[path_name]["correct"] is None for record in records)}
                      for path_name in ("no_memory", "fixed_retrieval", "agent_selected")},
            "usage": usage,
            "dependency": summarize_dependencies(dependency_maps) if dependency_maps else None,
            "cases": records, "mode": "live_ollama" if live else "key_aware_fake_control",
            "limitations": "Development-only synthetic labels; no independent human adjudication. "
                           "Fake mode tests evidence availability and plumbing, not answer quality or autonomous tool choices. "
                           "Live exact-answer scoring is deliberately strict. No memory writes leave the in-memory database."}
