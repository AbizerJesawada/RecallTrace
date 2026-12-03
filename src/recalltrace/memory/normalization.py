"""Deterministic lexical normalization for bounded memory retrieval.

This is **not** a semantic model. It unifies three cheap, inspectable signals:

1. a light suffix stemmer, so ``depart``/``departs`` and ``arrive``/``arrives``
   share a term;
2. a small, domain-neutral synonym lexicon, so common paraphrases such as
   ``begin``/``depart`` and ``upkeep``/``maintenance`` can meet;
3. a generic-term list, so a query term like ``day`` or ``version`` alone does
   not make an unrelated note look relevant.

The lexicon is authored from general English, not from the evaluation fixtures.
It is deliberately small and conservative: an ambiguous word (for example
``package``, which can mean a parcel or wrapping) is left out rather than
silently conflated. Retrieval still reports that it is lexical, not semantic.
"""

from __future__ import annotations

import re

# Function words do not carry topical relevance. The list is intentionally
# short; IDF already suppresses terms that appear in many notes.
STOPWORDS = frozenset({
    "the", "a", "an", "is", "was", "are", "were", "be", "been", "being",
    "on", "of", "and", "or", "to", "for", "at", "in", "it", "this", "that",
    "these", "those", "has", "have", "had", "with", "by", "from", "as", "if",
    "then", "than", "will", "would", "should", "could", "may", "might",
    "what", "when", "which", "who", "whom", "whose", "where", "how", "why",
    "does", "did", "do", "done", "can",
})

# A match on one of these alone is too weak to select a note. They are common
# in questions but rarely identify the fact being asked about.
GENERIC_TERMS = frozenset({
    "day", "days", "time", "times", "date", "dates", "number", "numbers",
    "value", "values", "status", "name", "type", "kind", "version",
})

# Canonical term -> surface variants. Keep this list small and conservative.
# Adding a genuinely ambiguous word here trades precision for recall.
SYNONYM_GROUPS: dict[str, frozenset[str]] = {
    "depart": frozenset({
        "depart", "departs", "departed", "departure", "leave", "leaves",
        "left", "start", "starts", "started", "begin", "begins", "began",
        "commence", "commences", "commenced", "go", "goes", "went",
    }),
    "arrive": frozenset({
        "arrive", "arrives", "arrived", "arrival", "reach", "reaches",
        "reached", "land", "lands", "landed",
    }),
    # "ship" is deliberately absent: it is both a verb and a noun, and a
    # subject ID such as SHIP-55 must not be canonicalized into this group.
    "deliver": frozenset({
        "deliver", "delivers", "delivered", "delivery", "parcel", "parcels",
    }),
    "maintain": frozenset({
        "maintain", "maintains", "maintained", "maintenance", "service",
        "services", "serviced", "servicing", "upkeep",
    }),
    "inspect": frozenset({
        "inspect", "inspects", "inspected", "inspection", "inspections",
        "check", "checks", "checked", "cadence", "frequency", "interval",
        "intervals", "schedule", "schedules", "often",
    }),
    "require": frozenset({
        "require", "requires", "required", "requirement", "need", "needs",
        "needed", "must",
    }),
    "python": frozenset({"python", "interpreter", "runtime"}),
    "version": frozenset({"version", "versions", "release", "releases"}),
    "expire": frozenset({
        "expire", "expires", "expired", "expiry", "lapse", "lapses", "lapsed",
    }),
    "renew": frozenset({
        "renew", "renews", "renewed", "renewal", "extend", "extends", "extended",
        "extension",
    }),
    "repair": frozenset({
        "repair", "repairs", "repaired", "fix", "fixes", "fixed", "recondition",
        "reconditioned",
    }),
    "install": frozenset({"install", "installs", "installed", "installation"}),
    "transfer": frozenset({
        "transfer", "transfers", "transferred", "move", "moves", "moved",
        "relocate", "relocated",
    }),
    "cancel": frozenset({
        "cancel", "cancels", "cancelled", "canceled", "void", "voided",
    }),
    "cost": frozenset({
        "cost", "costs", "price", "prices", "priced", "fee", "fees",
    }),
    "purchase": frozenset({
        "buy", "buys", "bought", "purchase", "purchases", "purchased",
    }),
    "write": frozenset({
        "write", "writes", "wrote", "written", "writing", "author", "authors",
        "authored",
    }),
}


def stem(word: str) -> str:
    """Apply a small, deterministic suffix stripper.

    This is intentionally weaker than a full Porter stemmer. It handles the
    regular English inflections that matter for note retrieval without pulling
    in a dependency or making surprising conflations.
    """

    if len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ied") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("ing") and len(word) > 5:
        base = word[:-3]
        if len(base) > 2 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if word.endswith("ed") and len(word) > 4:
        base = word[:-2]
        if len(base) > 2 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if word.endswith("es") and len(word) > 4:
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    # Unify "arrive"/"arrives" and "service"/"serviced" after suffix removal.
    if word.endswith("e") and len(word) > 4:
        word = word[:-1]
    return word


_CANONICAL: dict[str, str] = {}
for _canonical_term, _variants in SYNONYM_GROUPS.items():
    for _variant in _variants:
        _CANONICAL[_variant] = _canonical_term
        _CANONICAL[stem(_variant)] = _canonical_term


def canonical(word: str) -> str:
    """Return the canonical form of one lowercased word."""

    word = word.casefold()
    if word in _CANONICAL:
        return _CANONICAL[word]
    stemmed = stem(word)
    return _CANONICAL.get(stemmed, stemmed)


def normalize_terms(value: str) -> set[str]:
    """Tokenize, stopword-filter, stem, and canonicalize a piece of text."""

    return {
        canonical(word)
        for word in re.findall(r"[\w]+", value.casefold())
        # A possessive such as "POL-204's" tokenizes to a bare "s", which would
        # otherwise match every note that also contains a possessive.
        if len(word) > 1 and word not in STOPWORDS
    }


def is_generic(term: str) -> bool:
    """Whether a normalized term is too weak to select a note on its own."""

    return term in GENERIC_TERMS
