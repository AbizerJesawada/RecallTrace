"""Bounded lexical retrieval over current rows; no stale derived index/cache."""

from collections import Counter, defaultdict
from datetime import date
from math import log
from time import perf_counter

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recalltrace.memory.metadata import read_metadata
from recalltrace.memory.normalization import is_generic, normalize_terms
from recalltrace.memory.table import MemoryVersionRow


class RetrievalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=2000)
    subject: str = Field(min_length=1, max_length=100)
    as_of: date
    limit: int = Field(default=5, ge=1, le=20)
    context_characters: int = Field(default=4000, ge=1, le=20000)
    scan_limit: int = Field(default=1000, ge=1, le=10000)
    include_shared: bool = False


def tokens(value: str) -> set[str]:
    """Backward-compatible alias for the deterministic normalizer."""

    return normalize_terms(value)


def current_rows(session: Session, limit: int) -> list[MemoryVersionRow]:
    latest = select(MemoryVersionRow.memory_id, func.max(MemoryVersionRow.version).label("version")).where(
        MemoryVersionRow.branch == "active"
    ).group_by(MemoryVersionRow.memory_id).subquery()
    statement = select(MemoryVersionRow).join(latest,
        (MemoryVersionRow.memory_id == latest.c.memory_id) &
        (MemoryVersionRow.version == latest.c.version)
    ).where(MemoryVersionRow.branch == "active").order_by(MemoryVersionRow.memory_id).limit(limit + 1)
    rows = list(session.scalars(statement.execution_options(populate_existing=True)))
    if len(rows) > limit:
        raise ValueError("Retrieval scan budget exceeded; narrow the store or increase the explicit limit.")
    return rows


def retrieve_context(session: Session, request: RetrievalRequest) -> dict:
    started = perf_counter()
    trace, eligible, warnings = [], [], []
    rows = current_rows(session, request.scan_limit)
    for row in rows:
        metadata = read_metadata(row)
        reason = None
        if row.is_deleted:
            reason = "forgotten"
        elif metadata.subject != request.subject and not (
            request.include_shared and metadata.subject == "*"
        ):
            reason = "unknown_subject" if metadata.subject is None else "wrong_subject"
        elif metadata.valid_from and request.as_of < metadata.valid_from:
            reason = "not_yet_valid"
        elif metadata.valid_to and request.as_of > metadata.valid_to:
            reason = "expired"
        elif metadata.source_available is False:
            reason = "missing_source"
        if reason:
            trace.append({"memory_id": row.memory_id, "version": row.version, "reason": reason})
        else:
            if metadata.valid_from is None and metadata.valid_to is None:
                warnings.append({"memory_id": row.memory_id, "kind": "unknown_validity"})
            if metadata.source_available is None:
                warnings.append({"memory_id": row.memory_id, "kind": "source_availability_unknown"})
            eligible.append((row, metadata))
    groups = defaultdict(list)
    for row, metadata in eligible:
        if metadata.fact_key:
            groups[(metadata.subject, metadata.fact_key)].append(row)
    conflicts = {row.memory_id for group in groups.values()
                 if len({" ".join(row.content.casefold().split()) for row in group}) > 1
                 for row in group}
    content_terms = {row.memory_id: normalize_terms(row.content) for row, _ in eligible}
    key_terms = {row.memory_id: normalize_terms(meta.fact_key or "") for row, meta in eligible}
    document_frequency = Counter(term for words in content_terms.values() for term in words)
    corpus_size = len(content_terms)
    average_length = (
        sum(len(words) for words in content_terms.values()) / corpus_size
        if corpus_size else 0.0
    )
    # A repeated subject ID is a scope filter, not evidence of topical relevance.
    # Without removing it, every note for that subject appears to match.
    query = normalize_terms(request.query) - normalize_terms(request.subject)

    def inverse_document_frequency(term: str) -> float:
        df = document_frequency.get(term, 0)
        return log(1 + (corpus_size - df + 0.5) / (df + 0.5))

    def bm25(term: str, document_length: int) -> float:
        # Normalized terms are a set, so term frequency is binary. On short notes
        # length normalisation is the useful part. k1/b are the standard defaults.
        if average_length <= 0:
            return 0.0
        k1, b = 1.5, 0.75
        denominator = 1.0 + k1 * (1.0 - b + b * document_length / average_length)
        return inverse_document_frequency(term) * (k1 + 1.0) / denominator

    ranked = []
    for row, metadata in eligible:
        content_matches = query & content_terms[row.memory_id]
        key_matches = (query - content_matches) & key_terms[row.memory_id]
        # A note must match at least one term that actually identifies the fact.
        # Matching only "day" or "version" is too weak, but a structured fact
        # key such as "delivery-date" is a legitimate signal.
        specific_matches = {term for term in content_matches | key_matches if not is_generic(term)}
        if row.memory_id in conflicts:
            trace.append({"memory_id": row.memory_id, "version": row.version, "reason": "conflicting_fact"})
        elif not specific_matches:
            trace.append({"memory_id": row.memory_id, "version": row.version,
                          "reason": "no_lexical_match" if not content_matches and not key_matches
                          else "generic_only_match"})
        else:
            length = len(content_terms[row.memory_id])
            score = sum(bm25(term, length) for term in content_matches)
            # A fact-key-only match is a weaker, structured signal.
            score += 0.5 * sum(bm25(term, length) for term in key_matches)
            ranked.append((score, row, metadata, sorted(content_matches), sorted(key_matches)))
    ranked.sort(key=lambda value: (-value[0], value[1].memory_id))
    evidence, used, seen = [], 0, set()
    for score, row, metadata, content_matches, key_matches in ranked:
        signature = " ".join(row.content.casefold().split())
        line = f"- [{row.memory_id}] {row.content}\n"
        reason = "included"
        if signature in seen:
            reason = "duplicate"
        elif len(evidence) >= request.limit:
            reason = "retrieval_limit"
        elif used + len(line) > request.context_characters:
            reason = "context_budget"
        if reason == "included":
            seen.add(signature)
            used += len(line)
            evidence.append({"evidence_id": row.memory_id, "content": row.content,
                             "kind": "memory", "subject": metadata.subject,
                             "source_id": row.source, "version": row.version,
                             "fact_key": metadata.fact_key})
        trace.append({"memory_id": row.memory_id, "version": row.version,
                      "reason": reason, "score": round(score, 6),
                      "content_terms": content_matches, "fact_key_terms": key_matches})
    return {"evidence": evidence, "trace": trace, "warnings": warnings,
            "context_characters": used, "scanned": len(rows), "hits": len(evidence),
            "elapsed_seconds": perf_counter() - started,
            "ranking": "lexical_bm25_v3_normalized", "source_authenticity_verified": False}


def labelled_retrieval_scores(runs: list[tuple[dict, set[str]]]) -> dict:
    """Measure precision/recall on independently labelled expected memory IDs."""

    if not runs:
        raise ValueError("At least one labelled retrieval run is required")
    relevant_found = selected = relevant_total = 0
    for result, expected_ids in runs:
        actual = {item["evidence_id"] for item in result["evidence"]}
        relevant_found += len(actual & expected_ids)
        selected += len(actual)
        relevant_total += len(expected_ids)
    return {"precision": relevant_found / selected if selected else None,
            "recall": relevant_found / relevant_total if relevant_total else None,
            "selected": selected, "relevant_found": relevant_found,
            "relevant_total": relevant_total, "cases": len(runs)}
