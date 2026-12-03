# Plan 020: live reference data, CAS import, cited fundamentals, live verification (Phase 5)

Owner approved 2026-12-03 (go with the three recommendations): candidates file for corporate actions; Option A for live
PostgreSQL and Playwright (install and verify), Option B for Docker and Ollama (build and wire, report why not run); assumed-lag
filing dates tagged `filing_date_basis = ASSUMED_LAG`. Educational, not advice. Phase 6 (Graham-Buffett audit) is a separate plan.

## Decisions
- E1 Scraped corporate actions go to `config/corporate_actions_candidates.toml` (`source`, `fetched_at` per entry). Only entries the
  owner copies into `ledger_corporate_actions.toml` change holdings. Demergers and mergers are review items there, never applied.
- E2 Third-party libraries stay behind ports: `providers/cas/` (casparser, casparser-isin) and `providers/fundamentals/` (yfinance);
  `jugaad-data` and `yfinance` are also imported by `scripts/` for ingestion. Services see ports only; the concrete adapter is
  imported by `api/main.py` only. Optional extras `ingest` and `cas` in `pyproject.toml`; a fresh clone's tests need neither.
- E3 CAS password is a `SecretStr`, used once for parsing, never stored, logged, echoed or put in an error. Only the masked PAN is kept;
  name, email, mobile and address from the CAS are discarded. Holdings map by ISIN; ledger-derived holdings win, so gross assets are
  never double-counted. Snapshots are dated, append-only, labelled "as entered / CAS snapshot".
- E4 Fundamentals: each passage and snapshot carries `symbol`, `isin`, `source_type`, `filing_date`, `doc_id`, `filing_date_basis`.
  yfinance gives period ends only, so `filing_date = period_end + lag` (60 days quarterly, 90 annual, configurable), tagged
  `ASSUMED_LAG`; a date from NSE metadata is tagged `EXCHANGE`. Retrieval keeps `filing_date <= as_of`. No filings for an ISIN:
  "No verified filings ingested for this ISIN yet". Promoter pledge and auditor flags are Unavailable unless a source gives them.
- E5 Nifty 50 membership loads from `data/reference/` at API start (survivorship note kept); absent files give an explicit reason.
- E6 Live verification is reported per item as pass, fail or not run with the reason. No claim without observed output.

## Steps (one focused commit each, full suite green first)
1. Plan, spec stub, boundary tests for the new libraries (this step).
2. `fetch_reference.py`: jugaad-data Nifty 50 constituents and index bars; candidates file writer; validator; recorded-sample tests.
3. Nifty 50 membership in the API config; point-in-time tests; `digital_auditor` uses it.
4. CAS port, adapter, `/sources` upload, dedup by ISIN, snapshots (migration 0006), secret-hygiene tests, frontend upload.
5. Fundamentals port, adapter, `fetch_fundamentals.py`, chunk ingest, real retriever wiring, honest-empty researcher text.
6. Hardening: `UNVERIFIED_RATES` everywhere, `backend/evals/holdout.template.jsonl` and schema check, scheduled workflow (artifacts only).
7. Live verification: PostgreSQL 0001-0006, Playwright, then Docker and Ollama as far as this machine allows.
8. Docs: `docs/deploy.md`, spec 020, `CLAUDE.md`, specs index.

## Risks
- yfinance is unofficial and can break or rate-limit: scripts and a port only, failure is Unavailable, never an estimate.
- No real CAS PDF is available: tests use synthetic fixtures; the first real upload may expose parser quirks.
- Editing the approved providers boundary assertion (`STDLIB | {"httpx","app"}`) is needed to allow the two adapters; limited to that
  assertion, with an explicit per-file allow-list, and listed in the commit message.
- Phase 5 fills held and universe ISINs, not the whole Nifty 500.
