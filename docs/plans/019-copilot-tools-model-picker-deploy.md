# Plan 019: multi-tool Copilot, 3-click model picker, prompt-pack bridge, free-tier deploy (Phase 4)

## Context
Phases 1-3 are committed locally (014 data gaps, 016 order-independent import, 017 charges and pacing, 018 source hub, Overview,
audit card). Phase 4 turns the existing Ask screen (Features 010/011/015: LangGraph analyst, placeholder harness, numeric and semantic
guards, `AI_PROVIDER` from env) into a Copilot with three specialised tools, an in-app model switcher, a "bring your own subscription"
bridge, and a self-hostable deployment. Invariants that must hold: AI is never a source of a number (every figure traces to a
deterministic fact and passes the numeric guard), no buy/sell advice or price prediction, tests run with no AI credentials and no
network, `domain/` and `quant/` stay pure, every user-owned read is `user_id`-scoped and as-of safe.

Owner decisions (2026-12-03, recommended answers):
- **Keys:** BYOK keys live in **server process memory only**: never on disk, never logged, returned, repr'd or put in an error; lost on
  restart. Env and `backend/.env` keys keep working as today. No "remember on this machine" file.
- **Egress:** a hosted model or a prompt pack receives only the tool's **facts and retrieved passages**: never a PAN, account or source
  name, typed balance or raw trade row. The researcher's holding-level facts (quantity, average cost, cost weight) may be sent. Each hosted
  provider needs a **one-time consent**, and every call can show a **preview** of exactly what will be sent. A local Ollama model needs no consent.

## Design (what is reused, what is new)
Reused unchanged: `analyst/graph.py` (rules classifier, optional planner, tools mapping intent -> `Callable[[UUID, date], Sequence[Fact]]`),
`analyst/harness.py` (`draft_prompt`, placeholders, planner JSON validation), `analyst/numbers.check`, `analyst/semantics.semantic_errors`,
`analyst/llm_langchain.py`, `analyst/llm_openai.py`, `api/analyst_wiring.py` (service -> tools), `api/display.render_fact`,
`services/retrieval.py` (cutoff-safe `search`), 017 charges report, 016 coverage, 018 sources.

- **D1 Three tools.** Intents `digital_auditor` and `fundamental_researcher` join `analyst/classify.INTENTS` (narrow keyword rules; the frozen
  015 golden set is not edited, new cases go in a new file). Tools live in `api/copilot_tools.py` (api may import services; `analyst/` stays domain-only).
  `manual_breakdown` is NOT LLM-routed: typed parameters, deterministic, no model.
- **D2 `digital_auditor` facts:** ledger consistency (effective trades, unmatched sells, rejected rows, coverage gaps, stale sources), 006 bias costs,
  007 skill-versus-luck, 017 charge leakage (estimated charges, share of turnover, rates verified yes/no), each with an explicit assumption or
  confidence fact (never a bare number). Unavailable stays Unavailable with its reason.
- **D3 `fundamental_researcher`:** per held position at the as-of day: quantity, average cost, cost weight %, realized P&L (gross); unrealized only when
  priced, else Unavailable with reason. The holding is chosen by a typed `holding_isin` or by a deterministic match of held symbols in the question,
  never by the model. Passages come from `Retriever.search(cutoff=as_of)`; each is cited as `{source_type, filing_date, doc_id, chunk_id}` derived from
  the existing `source_id` and `published_at` (convention `filing:<ticker>:<id>` gives `source_type`; otherwise `document`). No schema change.
- **D4 Non-advisory guard (global):** new `analyst/advice_guard.py` rejects drafts that recommend or predict (buy/sell/hold advice, target price, "will rise",
  "undervalued"), falling back to raw facts exactly like a failed numeric check. Applies to every tool and to pasted prompt-pack answers.
- **D5 `manual_breakdown`** (`POST /api/copilot/breakdown`): `kind` = holding | date_range | batch | cashflow with typed params; returns exact Decimal tables with `*_display`
  (per-trade rows with running quantity and average cost, estimated charges, credits/debits by month). Pure `services/breakdown.py`, user-scoped, as-of safe.
- **D6 Runtime AI settings** (`analyst/runtime_settings.py`, held on `app.state`): selection (provider, model), keys (`SecretStr`, memory), consents. Layered over
  `ai_env()`: runtime > env. `GET /api/ai/providers` (Ollama auto-detected via `GET /api/tags` using httpx inside the existing `llm_openai.py`, so no import-boundary
  change; hosted providers show `configured` as a boolean only), `PUT /api/ai/selection`, `PUT|DELETE /api/ai/keys/{provider}`, `POST /api/ai/consent`.
  Ollama is used through its OpenAI-compatible `/v1` endpoint (existing adapter). Hosted: Groq, Gemini, Claude, OpenAI through `init_chat_model` with optional,
  pinned extras (lazy import); if a provider package cannot be pinned on this Python, fall back to that provider's OpenAI-compatible endpoint via the existing
  adapter. No hosted model list is hardcoded: the user picks or types a model id.
- **D7 3-click switcher:** Ollama = open Model, pick a detected model (2 clicks). Hosted = open Model, pick provider and model, paste key and consent (3 clicks).
  Unconfigured falls back to the offline template (existing behaviour); a hosted call without consent is 409 `consent_required`; a missing key is 503 `ai_provider_not_configured`.
- **D8 Copilot endpoints:** `POST /api/copilot/preview` (exact payload that would be sent, no model call), `POST /api/copilot/ask` (`tool`: auto | digital_auditor |
  fundamental_researcher, optional `holding_isin`; same answer shape as `/api/analyst/ask` plus `sources` and `egress`). `/api/analyst/ask` keeps working.
- **D9 Prompt-pack bridge:** `POST /api/copilot/pack` builds the same facts and passages and returns a number-locked prompt (facts listed with values; the model must
  write every number as `{{fact_name}}` and no digit) plus a `pack_id`; the server keeps the snapshot in memory (user-scoped, TTL, capped). `POST /api/copilot/pack/verify`
  `{pack_id, answer_text}` fills placeholders and runs numeric, semantic and advice guards; failure returns the raw facts, never the pasted prose. No network, no model.
- **D10 Frontend:** the Copilot drawer gets tabs: Ask (tool selector, holding picker, egress preview), Breakdown (form), Model (picker, key, consent), Prompt pack
  (copy, paste, verify). Server strings only; keys typed into `type="password"` fields and cleared after saving.
- **D11 Deploy:** `backend/Dockerfile` (pinned install with `constraints.txt`, runs `alembic upgrade head` then uvicorn), `frontend/Dockerfile` (build, then nginx static
  with a reverse proxy for the API paths), `docker-compose.yml` (`pgvector/pgvector` PostgreSQL with `CREATE EXTENSION vector` in an init script because migration 0003
  requires it pre-installed, backend, web, optional `ollama` profile), `.dockerignore`, `.env.example` additions, `docs/deploy.md`. No hosting free-tier limits are claimed.

## Steps (focused tests, full suite, one commit each; ask only for high-impact items)
1. Plan docs: `docs/plans/019-*.md` (this plan) and a spec stub. 
2. Advice guard + new display units + wiring in the graph; tests (blocked phrases, benign phrases, falls back to facts, pasted text path).
3. `digital_auditor` tool + intent + tests (point-in-time, isolation, unavailable explicit, confidence facts).
4. `fundamental_researcher` tool + sources + tests (cutoff-safe passages, holding resolution, no price prediction, citations carry type/date/doc).
5. `manual_breakdown` service and endpoint + tests (exact Decimal, user scope, as_of, each kind).
6. Runtime AI settings, providers/selection/keys/consent API, Ollama detection (httpx mocked) + tests (key never in any response, log, repr or error; consent gate; restart clears).
7. `/api/copilot/preview` and `/api/copilot/ask` (tool, holding, egress, sources) + tests; `/api/analyst/ask` regression.
8. Prompt-pack `pack` and `verify` + tests (number-lock, forged or extra digit rejected, wrong user or expired pack, advice blocked).
9. Frontend: drawer tabs, picker, tool selector, breakdown form, pack panel; regenerate types, record fixtures, vitest, lint, typecheck.
10. Deployment files and `docs/deploy.md`; validate with `docker compose config` and a build only if Docker is available, otherwise say it is unverified.
11. Specs, `CLAUDE.md` status, specs index; rerun the 015 golden-set tests.

## Critical files
- New: `analyst/advice_guard.py`, `analyst/runtime_settings.py`, `api/copilot_tools.py`, `api/routes/copilot.py`, `api/routes/ai_settings.py`, `services/breakdown.py`,
  `schemas/copilot.py`, `schemas/ai_settings.py`, `frontend/src/features/copilot/*`, `Dockerfile`s, `docker-compose.yml`, `docs/deploy.md`.
- Edited: `analyst/classify.py` (intents), `analyst/graph.py` (advice guard step), `analyst/service.py` and `analyst/llm_langchain.py` (settings override), `analyst/llm_openai.py`
  (Ollama model listing), `api/routes/analyst.py` (shared LLM builder), `api/display.py`, `api/main.py`, `pyproject.toml` and `constraints.txt` (optional extras), `AppShell.tsx` (drawer tabs).

## Verification
- Backend: `.venv/Scripts/python.exe -m pytest -q` from `backend/` with no `.env` and no network; AST import-boundary tests stay green (no new httpx module, `analyst/` domain-only).
- Leak tests: a sentinel key and PAN-shaped value are searched for in every response body, `caplog`, exception text, `repr` and the pack prompt.
- Egress tests: the assembled hosted prompt and the pack contain no PAN mask, source name, typed balance or trade row.
- Frontend: `npm run typecheck`, `npm run lint`, `npx vitest run --testTimeout=30000`; Playwright e2e is not run unless browsers are available.
- Manual (owner): start `uvicorn`, open the drawer, pick a local Ollama model, ask one question per tool, and paste a pack answer with and without a typed digit.

## Risks and limits
- Editing approved tests: only if a guard or intent change breaks one, limited to that assertion and ask first. The frozen 015 tuning set is not changed.
- New provider packages may not install on Python 3.14; the OpenAI-compatible fallback keeps the feature working without them.
- Memory-only keys mean re-entering after restart; documented. The researcher gives context and cited passages, not valuation or advice.
- Docker is not verified here unless installed; the live PostgreSQL and Ollama paths are verified only by the owner.
