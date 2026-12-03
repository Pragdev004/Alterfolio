# Plan 014: data gaps, corporate actions, Nifty 50 baseline

Status: proposed. Task 1 (sector map) is done in `1eb8c8a`. This plan covers the rest of 014.
No code before owner approval of this file.

## Problem
- Nifty 50 membership is not wired into the API, so the NIFTY luck baseline is Unavailable.
- The ledger fold ignores splits and bonuses: a bonus followed by a sell raises `oversell` and cost basis is distorted.
- `config/corporate_actions_reviewed.toml` only excludes listings from the luck test; it never adjusts the ledger.
- Reference CSVs (`backend/data/reference/*.csv`) are committed; the repo cannot go public with them.
- Behaviour archetype metrics carry no declared unit (API shows `unitless`).
- `docs/specs/README.md` is stale (007, 008, 009 status; no rows for 010, 011, 014, 015).

## Decisions
- D1 Reference data is fetched, not committed. `scripts/fetch_reference.py` writes dated files to
  `backend/data/reference/` (gitignored). Tests use a small synthetic fixture under `tests/fixtures/`.
  History scrub rewrites history: owner runs it, not Claude.
- D2 Nifty 50 membership loads from `ind_nifty50list_<date>.csv` into `Membership` tuples where the API builds the
  config. File date and count go into provenance. Missing file means Unavailable, never an assumed list.
- D3 Corporate actions are value objects `(isin, ex_date, kind, ratio: Decimal)`, kinds `split` and `bonus` only.
  Quantity before the ex-date scales by the ratio, total cost is unchanged, average cost is derived. Trades are never
  mutated. Oversell checks use the adjusted quantity. Demergers and other kinds stay excluded (Unavailable).
- D4 Source of actions is the owner-reviewed TOML register, extended with a `ratio` field. No automatic scraping.
  Real data is blocked on the NSE corporate-actions CSV; steps are tested with synthetic actions.
- D5 Units: `supporting_metrics` gains a declared unit per metric. Undeclared stays `unitless`. Schema version bump.

## Steps
0. This plan.
1. Docs hygiene: `docs/specs/README.md`, 014 spec stub, CLAUDE.md status line.
2. Reference-data path (D1).
3. Nifty 50 baseline (D2): point-in-time test, missing-file test.
4. Corporate-action fold (D3, D4): bonus-then-sell, split, ex-date after `as_of` changes nothing, Decimal only.
5. Declared units (D5): quant type, presenter, schema, display.
Each step: focused tests, full suite green, one conventional commit. Never push.

## As-built deviations
- Tests write their own CSVs, so no fixture was added. Ledger actions live in `config/ledger_corporate_actions.toml`, not the
  review register. See `docs/specs/014*.md`.

## Risks
- Step 5 changes a quant result shape; approved tests are never edited to pass. Stop and ask instead.
- Step 4 touches the holdings fold used by the import validator; the oversell and order-independence tests must stay green.
- No real corporate-action data until the owner supplies the NSE file.

## Out of scope
Phases 2-4 of the master prompt (016 import, statutory charges, PAN hub, copilot tools).
