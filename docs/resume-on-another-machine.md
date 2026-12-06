# Resuming on another machine

Everything that is code, tests, plans and specs is in git. Everything personal or secret is NOT, on purpose. This page lists both so a second
laptop can pick up exactly where the first one stopped.

## 1. Get the code
```
git clone https://github.com/Pragdev004/Alterfolio.git
cd Alterfolio            # then read CLAUDE.md section 1 (the status line) first: it says what is built and what is unverified
```
Already cloned? `git pull origin main` (fast-forward; nothing is force-pushed).

## 2. Install (Windows PowerShell shown; see CLAUDE.md section 5 for bash)
```
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -c constraints.txt -e ".[dev]"
python -m pytest -q                 # needs no database and no .env; expect all green, 14 skipped (the live-PostgreSQL tests)
cd ..\frontend
npm install
npm run typecheck ; npm run lint ; npm test -- --run
```

## 3. Run it without a database (synthetic world, in-memory)
```
cd backend ; python scripts/dev_server.py empty        # or valued | full | holdings ...   (API on :8000)
cd frontend ; npm run dev                              # app on http://localhost:5173
```
A real server needs `ALTERFOLIO_DATABASE_URL` (PostgreSQL only) in `backend/.env`, then `alembic upgrade head`.

## 4. What is NOT in git (recreate or copy it by hand)
| Item | Where | How |
|---|---|---|
| `backend/.env` | secrets and local settings | copy from `backend/.env.example` and fill in. Never commit it. |
| Zerodha app key and secret | `ALTERFOLIO_ZERODHA_API_KEY`, `ALTERFOLIO_ZERODHA_API_SECRET` in `.env` | from developers.kite.trade, your app's page (the secret can be regenerated there). The registered redirect URL must match the machine: `http://127.0.0.1:8000/brokers/zerodha/callback`. |
| Your corporate-action entries | `backend/config/ledger_corporate_actions.private.toml` (git-ignored) | copy the file across by hand, then set `ALTERFOLIO_LEDGER_CORPORATE_ACTIONS_PATH=config/ledger_corporate_actions.private.toml` in `.env`. Without it the register is empty and quantities after a bonus will look wrong. |
| Index and reference data | `backend/data/reference/` (git-ignored) | `python scripts/fetch_reference.py` |
| Private eval set | `backend/evals/holdout.jsonl` (git-ignored) | copy by hand if you need it; the template is `holdout.template.jsonl` |
| Your ledger | PostgreSQL, or in-memory in the synthetic world | export/import with the tradebook CSV; broker logins live in server memory and never persist |
| `node_modules`, `.venv` | local | step 2 |

## 5. Where the work stands (2026-12-06)
- Feature 033 (broker connect) is built: Zerodha adapter, live sync job, reconnect banner, history step, bring-your-own-app guide. Tests pass.
- NOT verified against a live Zerodha account: the adapter's field names, the 06:00 IST daily expiry, trade-id match with the Console CSV.
  The last live attempt stopped at Zerodha's "The user is not enabled for the app": the Kite user ID signed in on that browser did not match
  the Client ID on the app. Next step: compare the two, fix whichever is wrong, then connect, press Sync now and record what Zerodha returned.
- Full history cannot come from Kite (today's trades only); upload your Console tradebook CSV once.
- Plans: `docs/plans/033-broker-connect.md` (sections added 2026-12-06 describe each piece). Unfinished: Groww, Upstox, Fyers adapters and a
  holdings comparison.
