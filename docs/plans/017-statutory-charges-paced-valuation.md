# Plan 017: statutory charges (net of charges) and paced valuation with freshness

Phase 2 of the 2026-12 master prompt, parts 2-3. Feature 016 (order-independent import) is separate and done.
Educational, not advice. Every figure comes from deterministic code; nothing here is an estimate presented as fact.

## Decisions
- C1 Rates are DATA, not code: `config/statutory_charges.toml` holds dated periods (STT, stamp duty, exchange transaction charge
  per exchange, SEBI fee, GST, brokerage, DP charge). A period applies from `effective_from`; a trade before the first period
  has no rates and its charges are Unavailable (counted, never guessed).
- C2 `verified_on` is empty as shipped. The shipped numbers are my best recollection of equity-delivery rates and are NOT
  verified: while `verified_on` is empty every output says "rates not verified" and confidence is `UNVERIFIED_RATES`. The owner
  checks them against the exchange, SEBI and broker pages and sets the date.
- C3 Charges apply only to trades with `charges_provided=false` (imports). Provided fees are used as stored. Result: gross
  (stored fees only) and net-of-charges (estimated charges added) holdings cost and realized P&L, both labelled.
- C4 Pure `domain/statutory_charges.py` (Decimal, stdlib, no clock). The DP charge applies once per ISIN per sell day (IST); its
  default is 0 and the assumptions list says it is not included until the owner fills it in.
- C5 Net figures reuse the existing tolerant fold: entries get the estimated taxes added, then `fold_ledger(strict=False)`.
  Unmatched sells keep realized P&L None in both gross and net.
- C6 Pacing is server-owned, pure, stdlib: `domain/pacing.py` maps an instant to OPEN (Mon-Fri 09:15-15:30 IST) or CLOSED and a
  `refresh_after_seconds` (60 while open; until the next open, capped at 3600, when closed). Exchange holidays are NOT modelled
  and the text says so. The frontend uses the hint as its refetch interval; no per-second ticks, no client clock logic.
- C7 Freshness: the summary gains `freshness` (source labels, oldest and newest price time, stale and missing counts, one flag:
  CURRENT / STALE / PARTIAL / UNAVAILABLE, server text) and `pacing`. Additive fields only.

## Steps (focused tests, full suite, one commit each)
1. Plan (this file).
2. Domain charge calculation, config loader, tests (rates, rounding rule: none inside, per-period selection, DP once per day).
3. Charges service and `GET /portfolio/charges` (gross vs net, totals by kind, confidence, assumptions, `*_display`), schema,
   route, user isolation, point-in-time `as_of`.
4. Pacing and freshness in `GET /portfolio/summary`; frontend refetch interval and freshness line; types and fixtures.
5. Docs: spec 017, CLAUDE.md status.

## Risks
- Wrong or stale rates would mislead: hence C2. Contract notes round per order; we do not, and say "estimate".
- Frontend summary fixtures are recorded; re-record only `holdings` scenarios and discard unrelated noise.
- Live PostgreSQL is not exercised by this feature (no schema change).
