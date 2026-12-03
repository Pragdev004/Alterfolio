# Spec 017: statutory charges and paced valuation (as built)

Status: implemented. Plan: `docs/plans/017-statutory-charges-paced-valuation.md` (decisions C1-C7). Educational, not advice.

## Statutory charges: `GET /portfolio/charges[?as_of=<aware datetime>]`
- Rates are configured data (`config/statutory_charges.toml`, loaded by `services/charges_config.py`, strict). Periods apply from
  `effective_from`; a trade before the first period, or on an exchange with no rate, is counted in `trades_without_rates` and left
  uncharged. The file ships with `verified_on = ""`: the figures are NOT verified, and the response says
  `confidence: UNVERIFIED_RATES` with the sentence "not verified against the exchanges, SEBI or your broker". Setting a date
  switches it to `VERIFIED_RATES` (still "an estimate"). DP charge ships as 0 and the assumptions say it is not included.
- `domain/statutory_charges.py` computes STT (buy and sell), stamp duty (buy), exchange transaction charge (per exchange), SEBI fee,
  brokerage and GST (on brokerage + exchange + SEBI) as exact Decimals, not rounded per order. DP is flat per ISIN per sell day.
- `services/charges.py` adds the estimate only to trades with `charges_provided=false` (imports); fees a user typed are used as
  entered. Gross and net both go through the tolerant fold, so an unmatched sell has no realized P&L in either.
- `status`: ESTIMATED, PARTIAL (some trades had no rates), UNAVAILABLE (no rates), NOT_NEEDED (every trade carried its charges).
  Each figure has an `x_display`; missing figures show "Unavailable" with a reason. User-scoped and point-in-time (`as_of`).
- Wired for real server runs only (`create_app` loads the file when no session factory is injected); tests inject their own.

## Paced valuation and freshness: additive fields on `GET /portfolio/summary`
- `pacing` (`domain/pacing.py`): `market_state` OPEN (Mon-Fri 09:15-15:30 IST) or CLOSED, `refresh_after_seconds` (60 open; closed:
  until the next open, floor 60, cap 3600), `next_open` (UTC), `holidays_modelled: false`, and a sentence. Exchange holidays are not
  modelled. The frontend uses the hint as `refetchInterval`, keeps no clock logic, and does not poll a hidden tab.
- `freshness` (`services/portfolio_summary.freshness_of`): flag CURRENT / PARTIAL / STALE / UNAVAILABLE, `sources`, newest and oldest
  price time, `stale_count`, `missing_count`, and a sentence. Derived only from quotes actually used.
- Holdings shows both sentences under the valuation strip.

## Not built
- A frontend screen for charges (Phase 3 builds the calm dashboard); verified rates; per-contract-note rounding; intraday and F&O.
