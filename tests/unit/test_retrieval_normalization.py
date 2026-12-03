"""Regression tests for the normalized lexical retrieval layer."""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.database import Base
from recalltrace.memory.normalization import canonical, normalize_terms, stem
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.memory.store import add_memory


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    engine.dispose()


def note(session, name, content, **metadata):
    return add_memory(
        session,
        memory_id=name,
        content=content,
        memory_type="fact",
        source="fixture",
        metadata={"subject": "ORDER-003", **metadata},
    )


def query(session, text, **options):
    return retrieve_context(
        session,
        RetrievalRequest(query=text, subject="ORDER-003", as_of=date(2026, 9, 25), **options),
    )


def test_stemmer_unifies_regular_inflections():
    assert {stem("depart"), stem("departs"), stem("departed")} == {"depart"}
    assert {stem("arrive"), stem("arrives"), stem("arrived")} == {"arriv"}
    assert {stem("service"), stem("services"), stem("serviced"), stem("servicing")} == {"servic"}
    assert stem("inspection") == "inspection"


def test_synonyms_are_canonicalized_without_conflating_ambiguity():
    assert canonical("begin") == canonical("depart") == "depart"
    assert canonical("parcel") == canonical("delivered") == "deliver"
    assert canonical("upkeep") == canonical("serviced") == "maintain"
    assert canonical("cadence") == canonical("inspection") == "inspect"
    # "packaging" is wrapping, not a parcel; it must not become "deliver".
    assert canonical("packaging") != canonical("parcel")


def test_additional_general_synonyms_are_unified():
    assert canonical("lapsed") == canonical("expires") == "expire"
    assert canonical("extended") == canonical("renews") == "renew"
    assert canonical("fixed") == canonical("repairs") == "repair"
    assert canonical("moved") == canonical("transferred") == "transfer"
    assert canonical("voided") == canonical("cancelled") == "cancel"
    assert canonical("fee") == canonical("costs") == "cost"
    assert canonical("bought") == canonical("purchased") == "purchase"
    assert canonical("wrote") == canonical("written") == canonical("author") == "write"


def test_possessive_does_not_leak_a_bare_s_token():
    # "POL-204's" must not contribute a one-character "s" term, which would
    # match every other note that also uses a possessive.
    assert normalize_terms("POL-204's premium") == {"pol", "204", "premium"}
    assert "s" not in normalize_terms("the policy's renewal")


def test_normalize_terms_drops_stopwords():
    assert normalize_terms("When does the parcel arrive?") == {"deliver", "arrive"}
    assert normalize_terms("the and of to") == set()


def test_paraphrase_retrieval_finds_the_delivery_note(session):
    note(session, "delivery", "ORDER-003 was delivered on 2026-09-05.")
    result = query(session, "When did the parcel arrive?")
    assert [item["evidence_id"] for item in result["evidence"]] == ["delivery"]
    assert result["ranking"] == "lexical_bm25_v3_normalized"


def test_generic_term_alone_does_not_select_a_note(session):
    note(session, "runtime", "ATLAS uses Python 3.11.", fact_key="python-version")
    result = query(session, "Which database version is running?")
    assert result["evidence"] == []
    assert "generic_only_match" in {item["reason"] for item in result["trace"]}


def test_specific_fact_key_match_selects_a_note(session):
    # The content does not repeat the fact key, so the key is the only signal.
    note(session, "delivery", "ORDER-003 fact is 2026-09-05.", fact_key="delivery-date")
    result = query(session, "ORDER-003 delivery date")
    assert [item["evidence_id"] for item in result["evidence"]] == ["delivery"]


def test_subject_identifier_is_not_canonicalized_into_a_synonym():
    # "SHIP-55" is a subject ID, not the verb "ship".
    assert normalize_terms("SHIP-55") == {"ship", "55"}
    assert "deliver" not in normalize_terms("SHIP-55")


def test_parcel_query_works_when_the_subject_contains_ship(session):
    add_memory(
        session,
        memory_id="s-deliver",
        content="SHIP-55 delivers to Store 12 on 2026-12-02.",
        memory_type="fact",
        source="fixture",
        metadata={"subject": "SHIP-55", "fact_key": "delivery-date"},
    )
    result = retrieve_context(
        session,
        RetrievalRequest(query="When is SHIP-55's parcel delivered?", subject="SHIP-55",
                         as_of=date(2026, 12, 15)),
    )
    assert [item["evidence_id"] for item in result["evidence"]] == ["s-deliver"]


def test_ambiguous_word_does_not_create_a_false_match(session):
    note(session, "packaging", "ORDER-003 packaging was blue.")
    result = query(session, "When did the parcel arrive?")
    assert result["evidence"] == []


def test_unknown_subject_and_no_lexical_match_are_explained(session):
    note(session, "delivery", "ORDER-003 was delivered on 2026-09-05.")
    note(session, "other", "ORDER-999 was delivered on 2026-09-06.", subject="ORDER-999")
    note(session, "noise", "ORDER-003 packaging was blue.")
    result = query(session, "When did the parcel arrive?")
    assert [item["evidence_id"] for item in result["evidence"]] == ["delivery"]
    assert {item["reason"] for item in result["trace"]} == {
        "included", "wrong_subject", "no_lexical_match",
    }
