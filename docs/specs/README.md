# Feature specs (as built)

One file per delivered feature. These describe what the code does today and how it is verified. They are not plans:
the approved decisions live in `docs/plans/`, the product-level requirements in `docs/spec.md`, the architecture in
`docs/design.md`. If a spec here disagrees with the code, the code and its tests win; fix the spec.

| Spec | Feature | Status |
| --- | --- | --- |
| `001-trade-ledger-holdings.md` | Append-only trade ledger, holdings fold, REST API | Delivered |
| `002-1-tradebook-upload-reader.md` | Streaming multipart reader for the tradebook upload | Delivered (used by the import route) |
| `002-2-tradebook-parser.md` | Pure Zerodha tradebook CSV parser | Delivered (used by the import service) |
| `002-3-import-persistence-foundation.md` | Migration 0002, models, repositories, `HoldingKey` | Delivered (live PostgreSQL unverified) |
| `002-4-import-service.md` | Import service: dedupe, quarantine, oversell, batches, user lock | Delivered (live PostgreSQL unverified) |
| `002-5-api-and-holdings.md` | Import route, ISIN-required manual API, corrections, ISIN-grouped holdings | Delivered (live PostgreSQL unverified) |
| `003-market-data-portfolio-summary.md` | Market-data port, Yahoo adapter, `GET /portfolio/summary` | Delivered (live Yahoo unverified) |
| `004-quant-market-data-foundation.md` | Daily-bar port, Yahoo daily bars, `MarketBar`/`MarketSeries`, market-series service | Delivered, committed as `e7010bc` (live Yahoo unverified) |
| `005-backtesting-foundation.md` | Pure point-in-time daily-bar backtest engine (implementation contract) | Steps 1-6 committed (`acac749`, `55a03de`); awaiting owner review; D7 DECIDED: recorded in result, persisted later (`trial_count`) |
| `006-bias-cost-behaviour-profile.md` | Bias costs (disposition, chasing, overtrading) in INR and rule-based behaviour archetype | Implemented, committed `d6e64c3`; spec status: owner-approved 2026-10-14 |
| `007-luck-test.md` | Seeded luck test: closed round trips vs similar-alternative and Nifty 50 random portfolios, bootstrap interval | Implemented, committed `613a20e`; contract audit fixes applied |
| `008-regime-split.md` | Per-regime Feature 007 and 006 results; rule-based own-listing volatility regimes, expanding 33/67 percentiles | Implemented, committed `cab79be`; awaiting owner review |
| `009-rag-date-cutoff.md` | Date-cutoff retrieval: embedding port, pgvector chunks, user-scoped ingestion, search, cutoff audit | COMPLETE (owner-verified, live: PostgreSQL + Ollama, 2222 passed, 0 skipped) |
| `013-frontend.md` | Frontend: screens, endpoints used, Unavailable-never-0 UI rule, states, verdict wording | Proposed / Phase A, awaiting owner review (needs 013a) |
| `016-order-independent-import.md` | Store every valid trade, fold on read, unmatched sells flagged, coverage gaps | Owner approved 2026-12-03 (recommended answers); implemented: tolerant fold, import, analyses, UI copy, coverage, property and perf tests; live PostgreSQL unverified |
| `013a-analysis-read-api.md` | Read-only analysis API (per trip, regime, bias), display strings, latest sealed as_of | Implemented, awaiting owner review |
| `010-langgraph-analyst.md` | LangGraph analyst over structured quant output | Committed; spec status: UNREVIEWED BY OWNER |
| `011-portfolio-analysis-wiring.md` | Portfolio analysis service, `POST /api/analyst/ask`, offline demo | Committed; spec status: UNREVIEWED BY OWNER |
| `014-data-gaps-corporate-actions.md` | Nifty 50 baseline, corporate-action fold, reference-data path, declared units | Partial: fetch script, Nifty 50 snapshot loader, split/bonus fold committed; declared units pending |
| `017-statutory-charges-paced-valuation.md` | Estimated statutory charges (gross vs net, unverified rates labelled), paced valuation hint, price freshness | Implemented; rates unverified; no charges screen yet |
| `018-source-hub-dashboard-audit-card.md` | Masked-only PAN registry, typed append-only balances, Overview, audit card, three destinations | Implemented; live PostgreSQL unverified; no browser design pass |
| `019-copilot-tools-model-picker-deploy.md` | Three Copilot tools, in-app model picker, prompt-pack bridge, deployment files | Implemented (Docker, e2e, live models unverified) |

Not yet delivered: Feature 002 final review (docs sweep, live-PostgreSQL verification). Features 005-008: see their rows.
Post-fix results, 2026-10-16 (recorded, not rerun when this note was written): portable full suite 2,057 passed,
83 skipped; full live suite 2,140 passed, 0 skipped; targeted post-fix suite 87 passed, 0 skipped. Earlier 009
counts in its spec and plan are historical.

Rules for these files: Markdown under 200 lines; no real tradebook data, symbols, ids or prices; update the matching spec
in the same change as the code.
| `020-live-data-cas-fundamentals.md` | Live reference data, CAS import, cited fundamentals, live verification | Implemented (Docker, Ollama, real CAS PDF unverified) |
| `021-graham-buffett-audit.md` | Deterministic Graham-Buffett business and cash-quality checklist | Implemented (live model on checklist text unverified) |
