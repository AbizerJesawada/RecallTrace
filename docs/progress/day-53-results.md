# Day 53 — Decision Dependency Map, BM25, and scoped keys

This record covers the changes made after Day 51. It separates what is exact
(deterministic fixtures) from what is noisy (live models) and states which
holdout files are still blind.

## Code changes

1. **Decision Dependency Map** (`src/recalltrace/decision/dependency.py`, CLI,
   `POST /decision/dependencies`). Per-decision ablation reports load-bearing
   notes, redundant notes, notes sufficient alone, minimal supporting sets, a
   fragility ratio, and an aggregate blast radius. See
   [the feature doc](../decision-dependency-map.md).
2. **BM25 retrieval** (`lexical_bm25_v3_normalized`). Replaces the ad-hoc IDF
   sum with a standard BM25 term weight, keeps the normalized term set, and
   exposes `content_terms` and `fact_key_terms` per note so a match can be
   explained. This is still lexical, not semantic.
3. **Possessive and write/written fixes.** A note or query containing
   `POL-204's` tokenized to a bare `s`, which falsely matched every other
   possessive note. Single-character tokens are now dropped. `wrote`, `written`,
   and `author` are unified.
4. **Subject-scoped API keys** (`RECALLTRACE_API_KEYS`). A key maps to a
   principal and optional subject glob patterns. Scoped principals can only
   read/write their subjects and never list the whole store. Unscoped keys keep
   full scope; a malformed configuration fails closed with `503`.

## Deterministic retrieval (limit 2)

| Set | Precision | Recall | Notes |
| --- | ---: | ---: | --- |
| Development (11) | 0.643 | 1.000 | 9/9 relevant; unchanged from Day 51 |
| Old holdout (12, inspected) | 0.833 | 1.000 | 10/10; regression check only |
| Holdout v2 (14, consumed) | 1.000 | 1.000 | 10/10; no longer blind |
| Holdout v3 first run (20) | 0.733 | 0.786 | 11/14 relevant; see below |
| Holdout v3 post-fix (20) | 0.933 | 1.000 | 14/14; **not blind** |
| Holdout v4 first run (19) | 0.722 | 1.000 | 13/13 relevant; fresh and blind |

The BM25 change did not alter the dev or old-holdout precision/recall numbers.

### v3 first run (blind)

SHA-256 `e18b80fd40460a5b072be17a12fdb858098e4bf085db7fb9054f793cea5173f7`.

- Fixed retrieval and agent-selected paths: **17/20 correct**, 0 failed.
- Retrieval precision 0.733, recall 0.786.
- Failures exposed two real defects:
  - the possessive `'s` produced a bare `s` token, so `p-noise` ("folder is
    blue") matched `POL-204's` queries;
  - `wrote` did not match `written`, so the author cases were missed.

Both were fixed as general normalization improvements, not per-case labels.
The post-fix run is reported for completeness and is **not** a blind result.

### v4 first run (fresh, blind)

SHA-256 `fdf8be033c70ea3a7a140a34a27a8f8d41269bd8f49b4b3eb024340da438b233`.

- Fixed retrieval and agent-selected paths: **19/19 correct**, 0 failed.
- Retrieval precision 0.722, recall 1.000 (13/13 relevant).
- Extras are genuine lexical overlap, not hidden misses:
  - "When was RIG-14 last inspected?" also returns the inspection-interval note
    because both share the canonical term `inspect`;
  - "What tier was MEMBER-330 on before 2026?" returns recent membership notes
    because the year token `2026` appears in them.
- These extras do not change the key-aware oracle's answer, but they could
  distract a live model. That risk is not measured here.

Raw first-run, post-fix, and v4 reports are stored alongside this file.

## Dependency examples (development set)

- `return-date`: evidence `[r-delivery, r-window]`; `r-delivery` is
  load-bearing, `r-window` is redundant, minimal set `[r-delivery]`,
  fragility 0.5.
- `return-two-facts`: both notes load-bearing, minimal set
  `[r-window, r-delivery]`, fragility 1.0.
- `return-no-evidence`: baseline abstention needs no note, minimal set `[]`,
  fragility 0.0.

## Security scope

`tests/api/test_security_scoping.py` covers: scoped list filtering, cross-subject
read `403`, cross-subject retrieval `403`, out-of-scope create `403`, unscoped
full access, malformed config `503`, and unknown key `401`. This is still a
single-process, coarse-glob gate, not per-tenant isolation or HTTPS.

## Live Ollama runs on v4 (granite4.2:8b)

Command:

```powershell
python -m scripts.evaluate_lifecycle --dataset data/evaluation/lifecycle_holdout_v4.json --holdout --live --model granite4.2:8b --retrieval-limit 2
```

Two runs are reported. The first used the original prompt; the second added an
explicit output contract ("return only the requested value or values; join
multiple values with `'; '`"). The contract is a real usability change, not a
scoring change: the exact-match rubric was identical in both runs.

| Run | Path | Exact-match correct | Incorrect | Failed |
| --- | --- | ---: | ---: | ---: |
| Original prompt | Fixed retrieval | 12/19 | 6 | 1 |
| Original prompt | Agent-selected | 11/19 | 7 | 1 |
| Value-only contract | Fixed retrieval | **16/19** | 2 | 1 |
| Value-only contract | Agent-selected | **16/19** | 2 | 1 |

Value-only run usage: 58 agent model calls, 13,371 planner tokens, 5,495 answer
tokens, 67.5 s agent wall time, 29.0 s fixed-retrieval time on this machine.
Retrieval was unchanged (P 0.722/R 1.000). Saved as
`day-53-holdout-v4-live.json` (original) and
`day-53-holdout-v4-live-concise.json` (value-only).

Remaining misses in the value-only run:

- **One genuine temporal miss:** `membership-expired-tier` asked what tier the
  member was on *before 2026*. The model answered "Gold", the current tier,
  instead of recognizing that the Silver-tier note is expired.
- **One format-only miss:** `membership-tier` answered "Gold" instead of
  "Gold plan". Semantically right, exactly wrong.
- **One hard failure:** `equipment-expired-tech` raised `OllamaTaskError`
  ("inconsistent task answer") in the value-only run; the earlier run failed on
  `equipment-paraphrase-cadence` instead. Model failures are not stable across
  runs.

So the live agent improved materially but is **not** reliable: at least one
real temporal-scope error and one invocation failure remain, and the earlier
fake-control 19/19 must not be read as live-model accuracy.

## Test status

`python -m pytest -q` — **401 passed** before the documentation edits (the
suite grew from 381 with the dependency, scoping, and normalization tests).

## What is still not proven

- No independent human adjudication of any holdout labels.
- The live Ollama runs are single temperature-zero samples on one machine, not
  variance estimates. An explicit value-only contract raised exact match from
  12/19 to 16/19 on both paths, but one genuine temporal error and one unstable
  invocation failure remain.
- v3 and v4 are small (20 and 19 cases) and hand-authored after earlier
  failures, so they are blind on labels but not on the class of mistakes the
  author already knew about.
- No HTTPS deployment, no shared rate-limit backend, no second-machine run.
