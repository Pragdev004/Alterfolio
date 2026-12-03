# Spec 019: Copilot tools, model picker, prompt-pack bridge, deployment

Status: STUB. Plan approved 2026-12-03 (`docs/plans/019-copilot-tools-model-picker-deploy.md`, decisions D1-D11); no code yet.
This file becomes the as-built spec as steps 2-10 land; where it differs from the plan, this file wins.

Owner decisions: BYOK keys in server memory only (never disk, log, response or error); hosted models and prompt packs receive only
the tool's facts and retrieved passages (never PAN, account or source names, typed balances or raw trade rows), with one-time consent
per hosted provider and a preview of what will be sent; a local Ollama model needs no consent.

## Not built
Everything: advice guard, `digital_auditor`, `fundamental_researcher`, `manual_breakdown`, runtime AI settings and picker API,
`/api/copilot/*`, prompt pack and verify, Copilot drawer tabs, Dockerfiles, compose file, `docs/deploy.md`.
