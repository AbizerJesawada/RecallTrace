# Day 51 results — retrieval normalization, deployment controls, storage, instrumentation

This pass changed code in four areas, in the order requested: retrieval, then
security, then SQLite reliability, then agent instrumentation. Every number
below is a local synthetic measurement on this machine. None is a production
SLO, a multi-user security audit, or a general-reliability claim.

## 1. Retrieval: normalized lexical matching

The previous scorer compared raw lowercased words with IDF weighting. It
missed regular inflections (`depart`/`departs`, `arrive`/`arrives`) and simple
paraphrases (`begin`/`depart`, `upkeep`/`maintenance`, `interpreter`/`python`).

`src/recalltrace/memory/normalization.py` now provides:

- a light, deterministic suffix stemmer (not a full Porter stemmer);
- a small, conservative general-English synonym lexicon;
- a generic-term list so a query matching only `day`, `version`, or `date`
  does not select a note;
- separate scoring of `content` and structured `fact_key` terms, with a
  requirement that at least one **specific** (non-generic) term match.

The ranking label is now `lexical_idf_overlap_v2_normalized`. It is still
lexical, not semantic.

### Results at retrieval limit two

| Set | Before (raw overlap) | After (normalized) |
| --- | --- | --- |
| Dev (11 cases) | P 0.636, R 0.778 (7/9) | **P 0.643, R 1.000 (9/9)** |
| Old holdout (12 cases) | P 0.750, R 0.600 (6/10) | **P 0.833, R 1.000 (10/10)** |

The old holdout was already inspected in Day 48, so its post-change score is
**not blind**; it is a regression check, not new evidence.

### Fresh sealed holdout v2

`data/evaluation/lifecycle_holdout_v2.json`
(SHA-256 `35d001dcfa3c5eaaa60b632710c92a82dbea488be24ae72ee9ae9feadc08f3d0`)
was authored after the normalizer was frozen, with new domains (`logistics`,
`facilities`), new subject IDs, and paraphrase queries that were not in dev or
the old holdout. It was run once, blind:

- **First run: precision 1.000, recall 0.900 (9/10).**
- The one miss was `logistics-parcel`: the synonym group mapped the verb
  `ship` to `deliver`, so the subject ID `SHIP-55` was canonicalized to
  `deliver` and then subtracted as subject noise, emptying the query.
- That is a real defect, found only because the set was sealed. The ambiguous
  `ship`/`shipment` variants were removed from the `deliver` group and a
  regression test was added (`test_subject_identifier_is_not_canonicalized_into_a_synonym`).
- **Post-fix run on the same file: precision 1.000, recall 1.000 (10/10).**
  Because the file was used to find and fix the defect, this post-fix number
  is **no longer a blind holdout**. It is reported as a regression result, not
  as a fresh claim.

Both raw reports are stored as
[`day-51-holdout-v2-first-run.json`](day-51-holdout-v2-first-run.json) and
[`day-51-holdout-v2-post-fix.json`](day-51-holdout-v2-post-fix.json).

### Residual precision extras on dev

The normalized scorer still selects some non-relevant notes on the development
set, and these are disclosed rather than hidden:

- `r-window` is retrieved alongside `r-delivery` for the return-date and
  return-paraphrase cases (both mention time/date terms).
- `s-requirement` is retrieved alongside `s-runtime` for the three software
  cases (`requirement` and `runtime` are near-synonyms in this vocabulary).

Precision is therefore not 1.0 on dev. No threshold was added to force it to
1.0, because that would be tuning to the visible set.

### Scale

`python -m scripts.benchmark_retrieval --sizes 100 1000 5000` scanned 5000
synthetic notes in about **0.072 s** on this machine. Retrieval remains an
O(corpus) scan with an explicit `scan_limit`; no derived index or cache was
added, so results cannot go stale. This is a single local run, not a
concurrency or service-latency study.

## 2. Deployment controls (opt-in)

`src/recalltrace/reliability/security.py` adds a gate that is off by default so
the localhost workflow and the test suite are unchanged:

- `RECALLTRACE_API_KEY` — when set, every non-probe route requires
  `Authorization: Bearer <key>` or `X-API-Key: <key>`. Comparison is
  constant-time (`hmac.compare_digest`). `/health`, `/health/ready`, and the
  docs routes stay open as probes.
- `RECALLTRACE_RATE_LIMIT` — requests per minute per client, `0` disables.
  Implemented as an in-process sliding window; it bounds **one process only**.
- `RECALLTRACE_TRUST_PROXY` — when true, use the first `X-Forwarded-For` hop.
- Every response gets an `X-Request-ID` (caller value echoed or generated) and
  hardening headers (`nosniff`, `DENY`, `no-referrer`, `no-store`,
  restrictive `Permissions-Policy`).

This is a **shared-secret deployment gate, not multi-user identity or
per-tenant isolation**. Two users sharing a key are indistinguishable. It does
not replace HTTPS, per-user authorization, or an identity provider, and the
API remains localhost-only by default.

## 3. SQLite reliability

`configure_sqlite()` in `src/recalltrace/database.py` now applies, on every
connection:

- `journal_mode=WAL` (readers continue during a write);
- `busy_timeout=5000` (wait out a short writer lock instead of failing);
- `foreign_keys=ON` (SQLite defaults this off);
- `synchronous=NORMAL` (durable enough for WAL, fewer fsyncs than `FULL`).

`tests/unit/test_database_pragmas.py` asserts each setting on two separate
connections.

## 4. Agent and evaluation instrumentation

`evaluate_fixture()` now emits a `usage` block:

- `usage.agent.elapsed_seconds`, `model_calls`, `planner_tokens`,
  `answer_tokens`;
- `usage.fixed_retrieval.elapsed_seconds`, `tokens`;
- a note that fake-control token counts are `None` because the availability
  oracle makes no model call.

Token totals come from the agent's own `planner_usage`/`answer_usage` records;
they are `None` rather than invented when a provider did not report usage.

## Verification

- **381 backend tests pass** locally (`381 passed, 4 warnings in 18.20s`),
  up from 363 before this pass.
- New tests: `tests/unit/test_retrieval_normalization.py` (10),
  `tests/api/test_security.py` (6), `tests/unit/test_database_pragmas.py` (2).
- Dev and old-holdout scores were re-measured with the real CLI after the
  port, not with the prototype.
- Frontend, browser, remote CI, independent label adjudication, and a
  second-machine run were **not** part of this pass and remain open gates.

## What this does not prove

The synonym lexicon is hand-authored and small; it will miss paraphrases
outside its vocabulary. Retrieval is still lexical. The security gate is
single-tenant. The v2 holdout's post-fix score is no longer blind. Nothing here
establishes production latency, multi-user isolation, or general agent memory
reliability.
