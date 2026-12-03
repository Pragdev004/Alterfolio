# Spec 019: Copilot tools, model picker, prompt-pack bridge, deployment (as built)

Plan: `docs/plans/019-copilot-tools-model-picker-deploy.md` (decisions D1-D11). Where this file differs from the plan, this file wins.
Owner decisions (2026-12-03): BYOK keys live in server process memory only (never disk, log, response, repr or error; gone on restart;
env keys still work); hosted models and prompt packs receive only the tool's facts and retrieved passages, never a PAN, account or source
name, typed balance or raw trade row; one-time consent per hosted provider; a preview of what is sent; local Ollama needs no consent.

## 1. Tools (all deterministic facts; the model only words them)
- `digital_auditor` (`api/copilot_tools.py`): facts `audit.effective_trades`, `audit.unmatched_sells`, `audit.rejected_import_rows`,
  `audit.coverage_gaps`, `charges.estimated_total`, `charges.share_of_turnover`, `charges.trades_without_rates`. An audit question also
  routes to `bias_cost` and `luck_test`. Caveats (unverified rates, gaps) are appended as text, not as facts.
- `fundamental_researcher`: per held position `position.<SYMBOL>.quantity|average_cost|invested|cost_weight|realized_pnl`, or one
  Unavailable `position.selected`. The holding is a typed `holding_isin` or a deterministic symbol match in the question, never the model.
  Passages come from `Retriever.search(cutoff=as_of)`; a source is shown as `{source_type, filing_date, doc_id, chunk_id}`.
- `manual_breakdown` is not routed to a model: `POST /api/copilot/breakdown` with `kind` holding | date_range | batch | cashflow returns
  exact tables (`services/breakdown.py`, at most 500 rows, 3660 days; Decimal cells with a server `display`).
- Global non-advisory guard `analyst/advice_guard.py`: targets, valuation calls, "will rise", forecasts are rejected like a failed number
  check (draft falls back to raw facts). Applies to every tool and to pasted prompt-pack replies.

## 2. Model picker (`analyst/runtime_settings.py`, `api/routes/ai_settings.py`)
`GET /api/ai/providers`, `PUT|DELETE /api/ai/selection`, `PUT|DELETE /api/ai/keys/{provider}`, `POST /api/ai/consent`. Providers: ollama
(models detected from `GET /api/tags`, URL from `AI_OLLAMA_URL` only), groq, gemini, claude, openai. A response says whether a key exists and
where it came from, never the key. Hosted call without consent: 409 `consent_required`; no key: 503 `ai_provider_not_configured`. A generic
`AI_API_KEY` is ignored once a provider is chosen in the app. `api/llm_wiring.build_llm`: injected test model, then in-app choice, then env.

## 3. Ask, preview, pack
- `POST /api/copilot/preview`: no model call; returns facts with display, shown passages, the exact prompt, provider kind
  (offline | local | hosted | environment), `consent_needed`, `leaves_this_computer`.
- `POST /api/copilot/ask` (`tool` auto | digital_auditor | fundamental_researcher): same answer as `/api/analyst/ask` plus `tool`,
  `intents`, `sources`, `egress` (what was sent). A hosted prompt holding a PAN-shaped value is refused before sending (`analyst/egress.py`).
  `/api/analyst/ask` is unchanged in behaviour (shared tool assembly).
- `POST /api/copilot/pack`: number-locked prompt (`harness.pack_prompt`: rules, question, facts as `name = display`, passages). The server
  keeps the snapshot in `app.state.packs` (process memory, per user, 30 minute TTL, 20 per user, 200 total).
  `POST /api/copilot/pack/verify {pack_id, answer_text}` fills `{fact:NAME}`/`{doc:Dn}` and runs number, meaning, style and advice checks.
  Failure returns the raw facts and short problems, never the pasted prose. Unknown, expired or another user's pack: one 404 `pack_not_found`.

## 4. Frontend (`frontend/src/features/copilot/`)
Drawer tabs Ask (tool, holding ISIN, preview), Breakdown, Model (local pick in two clicks; hosted: password key field cleared on save,
consent checkbox, model id), Prompt pack (build, copy, paste, verify). Server strings only; no number is formatted in the frontend.

## 5. Deployment
`backend/Dockerfile`, `frontend/Dockerfile` + `nginx.conf`, `docker-compose.yml`, `deploy/init-pgvector.sql`, `.env.example`,
`docs/deploy.md`. Also fixed: `/overview`, `/sources`, `/audit` are screens and API paths; the Vite dev proxy and nginx now route by
`Accept` (verified against a running backend for the dev proxy).

## 6. Deviations from the plan
- Native `langchain-google-genai` / `langchain-anthropic` packages were not added: Gemini and Claude use their OpenAI-compatible endpoints.
- Placeholders are `{fact:NAME}` (the 015 harness syntax), not `{{name}}`.
- Frontend tests use inline mocked responses for the new endpoints; no recorded fixtures were added for them.

## 7. Verification and gaps
Backend full suite green (2863 passed, 92 skipped); frontend typecheck, lint, 178 vitest tests and build green. Not run: Playwright e2e,
Docker build/run, live PostgreSQL migrations 0004/0005, a real Ollama or hosted model.
