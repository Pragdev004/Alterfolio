# Plan 016: order-independent import (implementation)

Spec: `docs/specs/016-order-independent-import.md`. Owner approved 2026-12-03 with all six recommended answers
(aggregate bias on matched trips with a note; coverage from first/last trade; manual sells stay strict; same-instant buy first;
partly matched sell makes realized P&L Unavailable; Upload note that old-rule rejections need a re-import).

## Decisions made while planning
- P1 Fold gets `strict` mode. Strict (default, used by tests and legacy callers) raises on a sell above the held quantity.
  Tolerant (read path) matches what is held, records `unmatched` and `first_unmatched`, and never goes negative.
- P2 Manual `POST /trades` and corrections stay strict, but judge only NEW shortfall: reject when the unmatched total of the
  touched ISIN grows versus the same ledger without the candidate. Otherwise one old unmatched import would block the ISIN.
- P3 Canonical order drops `recorded_at`/`id` as early keys: (timestamp, BUY first, imported before manual, exchange,
  int(broker_trade_id), recorded_at, id). `LedgerEntry` gains `broker_trade_id`.
- P4 Import keeps only a cheap numeric-limit guard: per ISIN, cumulative buy amount and quantity must stay under `MAX_AMOUNT`
  (a bound on every running total). Known limit: which row trips it can depend on upload split (astronomically rare).
- P5 Analyses (`quant/bias_cost/cost_basis.py`): a pre-pass finds each epoch (since the position was last 0) that contains an
  unmatched sell, drops all its trades from the fold and records one exclusion naming the unmatched quantity. Other epochs and
  ISINs are unaffected. No cost or P&L is guessed.
- P6 Coverage: `import_batches.covered_from/covered_to` (nullable DATE, IST dates of all valid parsed rows, duplicates included),
  merged on read into ranges and gaps; `AnalysisReadService` cache key gains `coverage_version`.

## Steps (focused tests, full suite, one commit each)
1. Plan (this file).
2. Pure fold: P1, P3, `unmatched`; `LedgerService.holdings` tolerant; manual strictness P2.
3. Import service: remove oversell/quarantine, add `unmatched_sells`, P4; schema, route, frontend types.
4. Analyses: P5 and its point-in-time test.
5. Coverage: migration 0004 (check head first), model, repository, `/imports/status` fields, cache key.
6. Copy: remove "oldest first" (spec section 9), Upload lede and note, `errors.ts`, CLAUDE.md, specs; grep test.
7. Property test over upload permutations, owner repro, resolution, idempotence, 10,000-trade fold budget (100 ms).

## As-built deviations
- Migration is `0004` (head was 0003). Coverage backfill runs in Python (IST dates), skipped in offline `--sql` mode.
- Analyses do not use coverage, so the cache key stays `(user, as_of, ledger_version)`; no `coverage_version`.
- Unmatched reason text names the quantity but not the "before <date>" coverage start (needs coverage inside the analysis).
- Banner on Holdings, Trips, Trip detail and Costs comes from the existing `RejectedRowsWarning` component.

## Risks
- Approved tests that assert `oversell` at import, or `quarantined_isins`, are superseded by owner decision. Each edit is limited to
  those assertions and listed in the commit message; nothing else is weakened.
- Frontend upload screen and e2e change (step 6); run vitest, lint, typecheck.
- Live PostgreSQL migration cannot be verified here without `ALTERFOLIO_TEST_DATABASE_URL`; say so.
