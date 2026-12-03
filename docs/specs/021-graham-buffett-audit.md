# Spec 021: Graham-Buffett business and cash-quality checklist (as built)

Plan: `docs/plans/021-graham-buffett-audit.md` (F1-F7). Where this file differs from the plan, this file wins. Educational, not advice:
every item is a review trigger computed from reported statements, never a verdict, valuation or forecast.

## 1. The pure audit (`quant/fundamental_audit.py`)
Stdlib + `domain` only, `Decimal` in and out, no clock, no I/O. It drops any statement with `filing_date > as_of` and any trade after
`as_of` itself. Result: frozen `FundamentalAudit` with a JSON form (`schema_version`, `as_of`, `provenance`, `values`). Thirteen checks,
each PASS, FLAG or UNAVAILABLE with exact metrics and a plain reason; a missing line is never estimated.
- Graham: `earnings_streak` (profit every annual year, 3 years minimum), `debt_to_equity` (<= 1), `current_ratio` (>= 1.5),
  `interest_coverage` (>= 3; no interest expense passes with a reason), `earnings_yield` (latest annual profit over price x shares,
  compared with the configured G-Sec yield).
- Buffett: `cash_conversion` (operating cash flow over profit, every profitable year >= 0.8), `owner_earnings` (profit + depreciation -
  capex, > 0; UNAVAILABLE without capex), `return_consistency` (ROE and ROCE every year >= 12%, and not lifted by debt above 2x equity).
- Governance: `filing_freshness` (latest annual period end within 548 days), `growth_divergence` (receivables growth beating revenue
  growth by more than 15 points, or profit up while operating cash flow fell), `promoter_pledge` and `auditor_qualification`
  (UNAVAILABLE: not ingested).
- Position: `position_cross_check`: buys below the running average cost (a closed position starts over) that followed an annual
  statement, public that day, showing falling operating cash flow or rising debt. UNAVAILABLE after a split or bonus (prices are not
  comparable across it) and for financials.
- Banks and other financials (industry from the niftyindices files): debt to equity, current ratio, interest coverage, cash conversion,
  owner earnings, growth divergence and the position check are UNAVAILABLE with a stated reason; ROE is still judged, ROCE is skipped.
  Found on real data: a bank's operating cash flow reflects deposits and loans, so a "PASS" there would have been misleading.
- Thresholds are one `Thresholds` dataclass (documented defaults, recorded in `provenance`). They are conventions.

## 2. Inputs and configuration
- `shares_outstanding` joins the statement lines (adapter, port whitelist). Files fetched before this lack it until refetched.
- `config/benchmarks.toml` (`gsec_10y_yield`, `benchmark_source`, `verified_on`) first shipped empty; the owner filled it on 2026-12-03
  (7.30%, `CCIL / NSE India 10Y G-Sec`, a figure the owner supplied and Claude did not verify). The loader is strict (all three or none); with an
  empty file `earnings_yield` is UNAVAILABLE ("no verified 10-year G-Sec yield is configured"). The as-of price comes from
  the daily-bar port (`api/price_wiring.py`) and is fetched only when a benchmark is configured.
- `services/fundamental_audit_service.py` runs the audit for the user's held ISINs (user-scoped, end of the as-of day IST), with the
  sector map, the statement store and the benchmark.

## 3. Copilot and prompt pack
- `fundamental_researcher`: per holding, a status fact per check (`checklist.<SYMBOL>.<check>.status`; stored 0 = PASS, 1 = FLAG, else
  Unavailable; unit `CHECK`, shown as the word) plus the headline metric when it exists, cited as `statement:<doc_id>`. Notes give each
  non-PASS reason in words, the assumed-filing-date and unknown-industry cautions, and the "review triggers, not a verdict" line.
- `digital_auditor`: `checklist.holdings_checked`, `holdings_without_statements`, `pass_count`, `flag_count`, `unavailable_count`.
- Statuses carry no digit, so the numeric guard never sees one. Multiples display with the multiplication sign ("0.20x" would be read
  by the guard as a scaled number like 1.5k and rejected). The offline template builds no claim for a fact that shows a word.
- The advice guard also rejects intrinsic or fair value, margin-of-safety, "buy below/at/around", "bargain" and "buying opportunity".
  A rejected draft falls back to the raw checklist facts. Prompt packs use `{fact:checklist.<SYMBOL>.<check>.status}` the same way.

## 4. API and UI
- `GET /api/fundamentals/audit?as_of=` (default today IST): per held position `groups` of checks with server labels, formatted metrics,
  reasons, notes, filing-date citations (`EXCHANGE` or `ASSUMED_LAG`) and a `copilot_question`. User-scoped, point-in-time.
- Holdings screen: an expandable card per holding (native `details`) with PASS, FLAG and UNAVAILABLE pills, the server's strings
  verbatim, the statements used, and "Audit fundamentals in Copilot", which opens the drawer on Ask with the researcher tool, that ISIN
  and the question filled in. The section appears once prices have loaded.

## 5. Verification (2026-12-03)
Offline backend 3017 passed, 92 skipped; frontend typecheck, lint, 189 vitest, build; Playwright 10 mocked and 6 live specs (the new one
loads the real endpoint and checks the prefilled drawer). Real data: statements for RELIANCE, TCS, HDFCBANK and ADANIENT were fetched
and audited (TCS 9 PASS; Reliance flags current ratio, returns and receivables growth; Adani Enterprises flags 6; HDFC Bank 10 UNAVAILABLE),
and a TCS answer was produced through the real API with citations. NOT run: the live PostgreSQL suite for this feature (no schema change),
Docker, any Ollama or hosted model on checklist text (the golden eval set is unchanged and passes offline).

## 6. Open items for the owner
- Re-check the yield in `config/benchmarks.toml` when it moves; it drives the earnings-yield check.
- Thresholds are defaults, not advice; change `Thresholds` if you disagree. Promoter pledge, auditor remarks and quarterly lines are not ingested.
- yfinance carries about four annual years and a "Total Debt" that may include lease liabilities; the numbers are as reported by the source.
