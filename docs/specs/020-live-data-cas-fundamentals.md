# Spec 020: live reference data, CAS import, cited fundamentals, live verification (as built)

Plan: `docs/plans/020-live-data-cas-fundamentals.md` (E1-E6). Where this file differs from the plan, this file wins.
Owner decisions (2026-12-03): corporate-action candidates file; Option A (install and verify) for PostgreSQL and Playwright, Option B
(build, report why not run) for Docker and Ollama; assumed-lag filing dates tagged `ASSUMED_LAG`.

## 1. Reference data and corporate actions
- `scripts/fetch_reference.py --corporate-actions [--index-bars]` (jugaad-data, scripts only) writes
  `config/corporate_actions_candidates.toml`: `[[candidate]]` entries with `source` and `fetched_at`, plus `[[review]]` items.
  Nothing reads it: only entries copied into `ledger_corporate_actions.toml` change holdings. Pure classifier:
  `services/corporate_actions_candidates.py` (bonus and face-value split only; demergers, mergers and unparseable text go to review;
  a ratio with no exact decimal form, such as a 1:3 bonus, goes to review, never a rounded multiplier).
- First live pull (2026-12-03): 4 candidates and 5 review items for the universe ISINs (Reliance and Wipro bonuses confirmed).
- `services/analysis_config_builder.py`: the API now builds its `AnalysisConfig` from `config/` and `data/reference/` per user ledger
  (universe, reviewed windows, Nifty 50 snapshot with its survivorship note and file provenance). Missing files stay empty and the
  analyses answer Unavailable. Settings: `config_dir`, `reference_dir`, `fundamentals_dir` (env `ALTERFOLIO_*`).

## 2. CAS statements (`/sources`)
- Port `providers/cas/port.py`; adapter `providers/cas/casparser_adapter.py` (only file importing casparser; optional extra `cas`).
  The adapter drops name, email, mobile and address; keeps one masked PAN (conflicting PANs: none). Failures are `CasError` with fixed
  text raised `from None`, so neither the password nor file content can reach a log or response.
- Migration 0006 `cas_snapshots`, `cas_holdings` (append-only, same-user FK, masked-PAN CHECK, ISIN length, non-negative).
- `POST /sources/cas` (multipart `file` + `password`, 5 MiB, 2000 holdings) and `GET /sources/cas`. Each holding is flagged `in_ledger`
  by ISIN; the "not in your ledger" total excludes those, and the snapshot is NOT added to total assets (labelled "as entered / CAS
  snapshot"). Frontend: CAS panel on Sources; the password field clears as it is sent.

## 3. Fundamentals
- Port `providers/fundamentals/port.py` (`FinancialRecord`: raw statement lines as Decimals in whole rupees, `filing_date`,
  `filing_date_basis` EXCHANGE or ASSUMED_LAG, lags 60 days quarterly and 90 annual). Adapter `yfinance_adapter.py` (rounding half-even
  via the value's string form; capex stored as a positive outflow; a missing line is absent, never zero).
- `services/fundamentals_store.py`: one JSON file per ISIN under `data/reference/fundamentals/`; `records_as_of` returns only records
  with `filing_date <= as_of`. `scripts/fetch_fundamentals.py` upgrades a record to EXCHANGE when NSE published a filing for that period
  end (first live run: 9 of 11 records for one company), and `--ingest-chunks` can embed dated passages (needs Postgres and Ollama).
- `fundamental_researcher` adds `fundamentals.<SYMBOL>.{revenue,net_profit,operating_cash_flow,capex,total_debt,total_equity}` from the
  latest annual record public on the as-of day, cited as `statement:<doc_id>`. With nothing public it says "No verified filings
  ingested for this ISIN yet"; assumed dates and the missing promoter-pledge and auditor data are stated in the answer's notes.

## 4. Hardening
DP-charge note in the auditor; `backend/evals/holdout.template.jsonl` with a schema test (the owner's real `holdout.jsonl` is still
pending); `.github/workflows/update-reference-data.yml` uploads artifacts only (no commit, no push). Found and fixed on the way: the
Breakdown form let date kinds be submitted without dates; the Holdings table had a duplicate React key; local-model detection took
4.3 s with nothing running (now about 1.3 s); the dev server's shared SQLite connection collided under parallel requests (dev only).

## 5. Verification (what was actually run, 2026-12-03)
- PostgreSQL 16.2 + pgvector 0.6.2 (embedded `pgserver` wheel; its timezone files were supplied from `tzdata`): `alembic upgrade head`
  to 0006, downgrade to 0005 and back; raw PAN rejected on `profiles` and `cas_snapshots`, masked accepted; cross-user snapshot FK
  rejected; full suite with live URLs set: 3026 passed, 13 skipped; the no-`vector` migration test passes. The real server path
  (`create_app` without injection) answered 200 on eight endpoints.
- Offline suite: 2947 passed, 92 skipped. Frontend: typecheck, lint, 183 vitest, build. Playwright: 10 mocked and 5 live specs pass
  (live = real backend through the Vite proxy: Overview, Audit card, Sources, CAS refusal, four Copilot tabs, pack round trip).
- NOT run: Docker build/up, nginx routing, `docker compose config` (no Docker here); any Ollama or hosted model (live eval and
  embedding tests skip); a real CAS PDF (only synthetic models and a non-PDF were parsed); yfinance and NSE are unofficial and can
  change or block.

## 6. Open items for the owner
- `jugaad-data` is public domain ("YOLO" licence text), not MIT/Apache/BSD: used by scripts only; confirm acceptable.
- API passage retrieval stays unwired: an approved boundary test says the Ollama embedder is imported only by tests.
- Edited approved test assertions (limited, listed in commits): providers allow-list in `test_import_boundaries.py`.
- Promoter pledge, auditor flags and receivables history are not ingested; Phase 6 must treat them as UNAVAILABLE.
