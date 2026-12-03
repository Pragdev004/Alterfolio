# Plan 021: Graham-Buffett deterministic business and cash-quality audit (Phase 6)

Owner instruction 2026-12-03: "go ahead with phase 6" after Phase 5 (plan 020). Educational, not advice: every result is a historical
check of reported statements with PASS, FLAG or UNAVAILABLE. No price target, valuation call or forecast anywhere.

## Decisions
- F1 `quant/fundamental_audit.py`: pure, stdlib + domain only, `Decimal` in, `Decimal` out, no clock, no DB. It filters its own input by
  `filing_date <= as_of` (defence in depth) and never estimates a missing line. Result is a frozen dataclass with a JSON form
  (`schema_version`, `as_of`, `provenance`, `inputs`, `values`).
- F2 Checks (each PASS, FLAG or UNAVAILABLE with exact metrics and a reason):
  Graham: earnings streak (annual profit every year), debt to equity, current ratio, interest coverage, earnings yield against a
  configured 10-year G-Sec yield. Buffett: cash conversion (operating cash flow / profit), owner earnings proxy (profit + depreciation -
  capex), return consistency (ROE and ROCE every year, and not lifted by leverage). Governance: filing freshness, revenue vs
  receivables vs cash-flow divergence; promoter pledge and auditor qualification are UNAVAILABLE (not ingested). Position cross-check:
  buys that averaged down into falling operating cash flow or rising debt.
- F3 Thresholds are named constants in one `Thresholds` dataclass (defaults documented, overridable); they are review triggers, not
  verdicts. Banks and other financials: debt to equity, current ratio, interest coverage and ROCE are UNAVAILABLE ("not meaningful for
  financial companies") because their balance sheets work differently. The sector comes from the niftyindices industry in the reference files.
- F4 Benchmark yield: `config/benchmarks.toml` with `gsec_10y_yield`, `benchmark_source`, `verified_on`. It ships EMPTY (nothing invented):
  the earnings-yield check is UNAVAILABLE until the owner fills and dates it. Earnings yield also needs a reference price and shares
  outstanding; either missing gives UNAVAILABLE.
- F5 New statement line `shares_outstanding` (ordinary shares, from the balance sheet) in the port whitelist and the yfinance adapter.
  Existing store files lack it until refetched: those checks say so.
- F6 Facts for Copilot: each check yields a `CHECK` status fact (value 0 = PASS, 1 = FLAG, else Unavailable; shown as the word) plus its
  headline metric. The numeric guard therefore sees no digits in a status. The researcher gets per-holding checks with citations
  (`statement:<doc_id>`); `digital_auditor` gets portfolio-wide PASS/FLAG/UNAVAILABLE counts. The advice guard also rejects intrinsic or
  fair value claims.
- F7 API `GET /api/fundamentals/audit?as_of=` (held holdings, user-scoped, point-in-time); UI: expandable Business and cash quality
  checklist per holding on Holdings with pills, server `*_display` strings, citations and an "Audit fundamentals in Copilot" button
  that opens the drawer with a preset (researcher tool, that holding).

## Steps (focused tests, full suite, one commit each; commit only when green)
1. Plan, spec stub, benchmark config loader and file.
2. Pure audit module and tests (precision, point-in-time, UNAVAILABLE for partial filings, financials, thresholds, averaging down).
3. `shares_outstanding` line, audit service (store + ledger + sector + benchmark), display units.
4. Copilot integration: researcher and auditor facts, notes, advice-guard additions, prompt-pack placeholders; tests.
5. API endpoint, schemas, presenter; isolation and point-in-time tests.
6. Frontend checklist and Copilot preset; vitest, lint, typecheck, live Playwright.
7. Live check on real ingested statements, docs, `CLAUDE.md`, specs index.

## Risks
- yfinance gives about four annual periods and sparse quarters: the streak and consistency checks need at least 3 annual years, else
  UNAVAILABLE. Thresholds are conventions and may mislead for some industries: stated in every checklist note.
- Reference price for earnings yield may not be available point-in-time: the check is UNAVAILABLE rather than using a live quote.
