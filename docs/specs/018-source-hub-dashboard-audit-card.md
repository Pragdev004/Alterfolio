# Spec 018: PAN source hub, Overview, three destinations, audit card (as built)

Status: implemented. Plan: `docs/plans/018-source-hub-dashboard-audit-card.md` (decisions S1-S6). Owner decisions 2026-12-03:
masked-only PAN, typed dated balances for non-trade sources, three destinations. Educational, not advice.

## PAN and the registry (`/sources`)
- `domain/pan.py`: the raw PAN is validated (5 letters, 4 digits, 1 letter; 4th letter a holder type) and masked to `XXXXX1234E`
  inside `SourceService.create_profile`. It is never stored, hashed, logged, returned or echoed: the request field is a `SecretStr`,
  the error message is fixed text, the exception chain is cut, a CHECK rejects an unmasked value, and tests scan responses, every
  database text column and the logs. Distinct PANs can share a mask; uniqueness is not claimed.
- `profiles` (label, masked PAN) own `sources` (BROKER, DEMAT, BANK, LOAN, CREDIT; optional broker code). Sources are added by hand.
  `source_balances` is append-only (typed, dated, >= 0, under MAX_AMOUNT, not future-dated; correction = new row; latest `recorded_at`
  for the latest `as_of` <= the viewed day wins). Migration 0005; live PostgreSQL unverified.
- Status is derived: a broker source with a code reads the newest import batch time; a typed source reads its newest balance time;
  STALE after 45 days, still shown as entered. Routes: `GET /sources[?as_of]`, `POST /sources/profiles`, `POST /sources`,
  `POST|GET /sources/{id}/balances`. No update or delete route exists. The schema is named `SourceProfileOut` (the analysis
  `ProfileOut` already owns that OpenAPI name).

## Overview (`GET /overview`)
- Total assets = holdings at the latest price (existing valuation) + typed asset balances. Liabilities = typed LOAN and CREDIT
  balances; Unavailable (never 0) until entered, and when any liability source has no balance. Net worth only when assets are fully
  priced and liabilities known. Realized before and after estimated charges (`services/charges.realized_totals`, shared with the card),
  unrealized from the valuation, trading cashflow (sell value in, buy value out, before charges) from the ledger only.
- Limits stated on the page: transfers between accounts are not modelled; holdings are keyed by ISIN so NSE and BSE count once; no
  demat or CAS import exists, so broker and demat views cannot overlap.

## Audit card (`GET /audit/card[?as_of]`)
- Server-built lines (archetype, three bias costs, estimated charges, realized after charges, versus same-sector and Nifty 50
  random portfolios) and disclosures (heuristic limits, caveats, rates confidence, import warnings, coverage gaps cut at the as-of day).
  Names no account, ISIN, symbol or PAN. The frontend draws the strings to a PNG in the browser (`shared/card.ts`) on a click;
  nothing is uploaded.

## Shell
- Three destinations: Overview, Audit & Holdings (Holdings, Trips, Costs), Sources & PAN Vault (Sources, Upload), plus a collapsible
  Copilot drawer holding the existing Ask screen. `/` opens Overview; every old URL works. `g` then o, h, t, c, s, u, a.

## Not built
- Importing demat or CAS holdings; an automatic bank or loan feed; transfers versus income and expense; PAN-based de-duplication
  across profiles; polling on Overview (it refetches on focus; Holdings is the paced screen); Playwright coverage of the new screens;
  a visual design pass in a real browser (checked by tests and typecheck only).
