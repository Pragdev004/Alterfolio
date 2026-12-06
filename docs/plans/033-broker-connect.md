# 033 Broker connect: sync trades without a CSV

Status: Phases 1 and 2 built 2026-12-04, uncommitted, Zerodha adapter written from public docs and NOT yet checked against a live account.
Phases 0 (live spike), 3 and 4 remain. Owner decisions 2026-12-04: hybrid broker APIs; first brokers
Zerodha, Groww, Upstox, Fyers; credentials in memory only. "flip" was named but not identified, so it is out of scope until the owner says which broker it is.

## Goal
Three steps instead of a file: 1) pick a broker in a dropdown, 2) connect (your own API key and secret), 3) authorise (the
broker's own login, or a pasted token). Trades then arrive by sync, deduped by the ledger key, with coverage recorded honestly.

## What each API can do (web research 2026-12-04; to be re-verified in the Phase 0 spike)
| Broker | Auth | Trades | History |
|---|---|---|---|
| Zerodha (Kite Connect) | free personal app, OAuth redirect, daily login | today's trades, holdings | none (tradebook is Console-only) |
| Groww | token made by hand in settings, expires 6 AM daily | today's orders and trades | day only |
| Upstox | OAuth app | `GET /v2/charges/historical-trades`, date range | yes (forum reports of gaps) |
| Fyers | OAuth app | trade history by date range | yes (default current FY) |

So sync adds new trades everywhere and backfills where the API allows; CSV and CAS stay for older history. The UI states each
broker's limit in words. Account Aggregator is out of v1 (needs a regulated entity or licensed gateway; trade prices unconfirmed).

## Design
- Port `providers/broker/port.py`: read-only `BrokerConnector` (`begin`, `complete`, `fetch_trades`), failures as values, no order methods (a test asserts it).
- Adapters over httpx (`zerodha`, `upstox`, `fyers`, `groww`), Decimal from strings, no floats. Trades normalise to `ParsedTradeRow` with a broker code each.
- Services: `TradebookImportService.import_parsed` stores parsed rows for any broker (done in step 1); `broker_sync.py` and an in-memory session store
  modelled on `analyst/runtime_settings.py` (masked secret, cleared on restart). No token or key reaches the disk or the database.
- Routes `api/routes/brokers.py`: catalogue, connect, callback (checks `state`), paste token, sync, disconnect; all `user_id`-scoped.
- A sync is an `import_batches` row, so `covered_from/to` and `GET /imports/status` work unchanged. A connected broker is a BROKER source with its own sync status.
- Frontend `features/connect/ConnectBrokerDialog.tsx` on `useDialog` and `exitMotion`; entry points on Sources and Upload; "Re-authorise" when a daily token expires.

## Risks to settle first (Phase 0, owner's own read-only login)
1. ISIN: holding identity is ISIN. A trade without one becomes a separate NULL-ISIN holding. Resolve from public instrument masters or reference data; never guess.
2. Trade id equality between the Kite API and the Console CSV, or API and CSV rows double count. Prove with a sync preview ("N new, M already in your ledger").
3. Exact fields, date limits, rate limits per broker.

## Rules
- Read-only scopes; the app never places an order. Secrets are never logged, echoed, stored or put in URLs (beyond the OAuth `state` and code); tests scan DB and logs.
- No login exists and the app binds to loopback: the callback is valid only on `127.0.0.1`.
- `tests/test_import_boundaries.py` needs an allowlist entry for the new port and httpx files: an approved test, so it needs the owner's explicit OK first.
- Update `CLAUDE.md` §2/§4 and `docs/plans/018` line 12 ("every source is added by the user") when the feature lands.
- The owner logs in on the broker's own page; passwords are never typed or seen here.

## Phases
0 spike (needs the owner's credentials) | 1 core: `import_parsed` (done), port, session store, sync service, routes, fake connector, Zerodha adapter |
2 frontend dialog and tests | 3 Upstox and Fyers | 4 Groww. Each ends green: focused tests, then the full suite; commit only on approval.

## Done so far (backend 3129 passed, 14 skipped; frontend 371 passed)
- `TradebookImportService.import_parsed` (rows carry their own broker; canonical order tolerates text trade ids; optional `covered` range). CSV behaviour unchanged.
- `domain/secret.py`; `providers/broker/{port,http,zerodha,registry}.py` (read-only port, the one httpx file, Zerodha, the broker list); `services/{broker_sessions,broker_sync}.py`
  (memory-only store, connect/complete/paste/sync/disconnect); `api/routes/brokers.py` + presenter + schemas; `TradeRepository.isin_for_listing`; settings
  `public_base_url` and `frontend_url`. Boundary test: two additive allowlist entries (the port, `providers/broker/http.py`); adding a broker needs none.
- Frontend `features/connect/` (3-step dialog, Sources panel, Upload entry point, sync result), Vite proxy `/brokers`, hooks in `queries.ts`.
- ISIN: a broker trade without one is matched only to the user's own earlier trades; otherwise it is reported as `isin_unresolved`, never stored.

## Change 2026-12-04 (owner): no typed keys, PAN cannot find brokers
- Users type no key or secret. Alterfolio's OWN registered app per broker lives in server settings (`ALTERFOLIO_ZERODHA_API_KEY`, `..._API_SECRET` in
  `backend/.env`); step 2 is one click, step 3 is the broker's own login. A broker with no app registered shows the one-time setup instead
  (`docs/broker-app-registration.md`). `GET /brokers` reports `configured`.
- PAN to brokers: no public service does this; the NSDL/CDSL CAS lists demat accounts and is already imported. Raw PAN is never stored.
- Multi-user (other people logging in through the app) needs each broker's approval, free but not guaranteed, plus a hosted server for the app
  secret. Until then the flow works for the server owner's own account. Owner chose "official multi-user, no spend": the approvals are the next step.

## Known gaps
Live spike not done (Kite field names, `redirect_params` state echo, trade-id match with the Console CSV, ISIN presence). The uvicorn access log
prints the callback URL with its one-time `request_token`; it needs the API secret to be used, but a log filter is still worth adding.
`schema.d.ts` is stale, so broker types are hand-written. Docker/compose has no `ALTERFOLIO_PUBLIC_BASE_URL` yet. Upstox, Fyers, Groww adapters not written.

## Bring your own app, with a live guide (owner-approved 2026-12-06)
Why: a Kite personal app only enables its owner, so other users hit "The user is not enabled for the app". No API creates an app and none is automated: the user makes
their own free Personal app (about two minutes) and pastes its key and secret once. `POST /brokers/{code}/connect` takes an optional body `{api_key, api_secret}`;
precedence: body, then the login's stored credentials (so Reconnect reuses them), then the server's app. The secret is a `SecretStr`/`Secret`, held in process
memory only, never returned or logged, cleared on restart or Disconnect. `complete` now reads the stored credentials, not the server app. The guide text is the
adapter's (`BrokerInfo.own_app_guide`, steps with copyable values; `{redirect_uri}` is filled by the presenter); the dialog ticks steps as the user goes and
carries the two Zerodha errors users hit ("not enabled for the app", "expired connect session") with their fix. The server-app one-click path stays.

## Live sync and the history step (owner-approved 2026-12-06)
History: Kite returns today's trades only and Console has no API, so full history is ONE tradebook upload. The connected row and the last dialog step show the
server's `history_text` plus a Console link and a link to Upload. No Console login is automated: no password, TOTP or cookie is ever held.
Live: `services/broker_autosync.py`, a deterministic job (not an AI agent). While the market is OPEN (`domain/pacing`) it syncs every authorised
(user, broker) once a minute; the ledger dedupes by trade id. `token_expired` stops it for that login and shows the reconnect banner; `rate_limited`
cools that login for 5 minutes; other failures are skipped with no detail logged. Needs a live process and a morning login. The frontend refetches the
ledger-derived queries when a broker's last-sync text changes. Setting `ALTERFOLIO_BROKER_AUTOSYNC` (default on). Not built: holdings comparison.

## Reconnect banner (2026-12-06)
A login that ended shows a banner on every screen with one Reconnect click (starts the broker's own login; a token broker opens the dialog). The server
says when: `expired` (a broker call returned `token_expired`; remembered in memory as `lapsed_at`, cleared by the next authorisation) or `daily` (a broker
with `daily_login` past the first 06:00 IST after it was authorised, `domain/broker_login.py`). The 06:00 rule is from public docs, NOT live-verified, so
its sentence says "probably". `GET /brokers` gains `needs_reconnect` and `reconnect_text`; the list refetches every 5 minutes. Nothing re-syncs by itself.
