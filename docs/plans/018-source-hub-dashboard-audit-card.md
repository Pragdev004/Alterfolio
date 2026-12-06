# Plan 018: PAN source hub, calm Overview dashboard, three destinations, shareable audit card

Phase 3 of the 2026-12 master prompt. Owner decisions (2026-12-03, recommended answers): PAN is stored MASKED ONLY; typed dated
balances are allowed for non-trade sources; navigation becomes three destinations plus a Copilot drawer, all URLs kept.

## Decisions
- S1 PAN (`domain/pan.py`): the raw PAN is validated (5 letters, 4 digits, 1 letter; 4th letter a known holder type) and masked
  to `XXXXX1234F` in the request handler's service call. The raw value is never stored, hashed, logged, returned or put in an error
  message or exception; the field is a `SecretStr`. Tests scan the response, every database text column and the logs for it.
  Distinct PANs can share a mask; no uniqueness is claimed.
- S2 Registry: `profiles` (label, masked PAN) own `sources` (kind BROKER, DEMAT, BANK, LOAN, CREDIT; name; optional broker code).
  No public API can discover accounts, so every source is added by the user (Feature 033 adds an optional broker connection for trades, see plan 033). Sync status is derived, never claimed: a BROKER source
  with a broker code reads the newest import batch time; a typed source reads its newest balance time and is flagged STALE after 45 days.
- S3 Balances (`source_balances`): append-only, dated, typed amounts (>= 0, under MAX_AMOUNT). BANK, DEMAT, BROKER are assets;
  LOAN, CREDIT are liabilities (by kind). A correction is a new row; the latest `recorded_at` for the latest `as_of` <= the viewed
  day wins. Always shown as "as you entered, on <date>". Trades stay import-only.
- S4 Overview (`GET /overview`): total assets = market value of holdings (existing valuation, partial/unavailable kept) + typed
  asset balances; liabilities = typed liability balances, Unavailable (never 0) when none are entered; net worth only when both parts
  are known; realized and unrealized P&L (gross and net of estimated charges, with the 017 confidence label); trading cashflow:
  credits = sell proceeds, debits = buy cost, from the ledger only. Transfers between accounts are not modelled and the cashflow
  card says "trading cashflow". Holdings are keyed by ISIN, so a stock held on NSE and BSE counts once; there is no demat or CAS
  import yet, so broker versus demat overlap cannot occur and the text says so.
- S5 Audit card (`GET /audit/card`): server-built facts and wording only (archetype, bias cost, charges, skill-versus-luck line,
  confidence and data disclosures). The frontend draws the server strings to a canvas and downloads a PNG on a click; nothing is
  uploaded. No PAN, no ISIN, no account names on the card.
- S6 Shell: Overview, Audit & Holdings (Holdings, Trips, Costs as sub-navigation), Sources & PAN Vault (registry, balances, Upload),
  and a collapsible Copilot drawer holding the existing Ask screen (Phase 4 adds the tools). Existing routes keep working.

## Steps (focused tests, full suite, one commit each)
1. Plan. 2. PAN domain + models + migration 0005 + repositories + registry API + tests (isolation, append-only, PAN never leaks).
3. Overview service and endpoint + tests (unavailable never 0, point-in-time). 4. Audit card endpoint + tests.
5. Frontend: shell, Overview, Sources, card PNG, drawer, types, fixtures, vitest. 6. Spec, CLAUDE.md, index.

## Risks
- Live PostgreSQL migration is unverified here. Manual balances are typed data: the UI labels them so and never mixes them silently.
- Existing shell tests and the e2e smoke test assume the five-item rail; they change only where the rail changes.
