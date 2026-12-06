# Landing, OTP sign-in and accounts: Implementation Plan

> **For agentic workers:** superpowers:executing-plans with superpowers:test-driven-development. No commits or pushes (owner instruction).

**Goal:** A public landing page, a phone or Gmail OTP sign-in, and stored accounts with a synced profile, without changing the dashboard.
**Architecture:** Spec `docs/superpowers/specs/2026-12-04-landing-otp-accounts-design.md`. Backend: model, repositories, `AuthService`, routes, cookie
session. Frontend: two public routes plus a profile sync. **Stack:** FastAPI, SQLAlchemy 2, Alembic, pytest; React, TypeScript, Vitest, MSW.

## Task order (each: failing test, minimal code, green, checkpoint)
1. `domain/auth.py` pure rules (phone and email normalising, masking, OTP constants, `OtpDeliveryError`). Test `tests/test_auth_domain.py`.
2. Models `models/user.py` (new columns), `models/auth.py` (`OtpChallenge`, `AuthSession`), migration `0007`, `migrations/env.py` import.
   Tests: existing `test_migration.py` (models match migration, clean downgrade) plus `tests/test_auth_models.py` (constraints).
3. `repositories/auth_repository.py`: `AccountRepository`, `OtpRepository`, `SessionRepository`. Test `tests/test_auth_repository.py`.
4. `services/auth.py`: `AuthService.request_otp`, `verify_otp`, `profile`, `update_profile`, `logout`, `user_for_session`; `OtpSender` protocol.
   Test `tests/test_auth_service.py`: hashed storage, expiry, attempts, cooldown, hourly limit, retire older challenge, first account claims the local ledger.
5. `providers/otp/{console,smtp,twilio_sms}.py` (stdlib only). Test `tests/test_otp_providers.py` with fake SMTP and a fake `urlopen`.
6. API: settings, `api/otp_wiring.py`, `api/routes/auth.py`, schemas, `deps.get_current_user_id` cookie lookup, `create_app` wiring.
   Test `tests/test_auth_api.py`: flow, cookie flags, me, patch, logout, rate limits, signed-out falls back to the local user, user isolation.
7. Boundaries: run `test_import_boundaries.py`, `test_analyst_boundaries.py`, `test_ingest_boundaries.py` unchanged.
8. Frontend API layer: `shared/api/auth.ts` hooks (`useMe`, `useRequestOtp`, `useVerifyOtp`, `useSaveProfile`, `useLogout`) and test handlers default `GET /api/auth/me` to 401.
9. `/login`: `features/auth/LoginScreen.tsx`, `OtpInput.tsx`, `phone.ts` (format check mirrors the server). Test `LoginScreen.test.tsx`.
10. `/`: `features/landing/LandingPage.tsx`, `SamplePreview.tsx`, `landing.css`; router restructure so `/` is public. Tests `Landing.test.tsx`, update the
    "is where the app opens" test (signed out: landing; signed in: redirect).
11. Profile sync: `app/useAccountSync.ts`, Profile panel account row and Sign out. Test `AccountSync.test.tsx`.
12. Verify: `pytest`, `tsc`, `eslint`, `vitest`, `build`, detector, a real-browser look with the demo server. Report exact counts.

## Rules
Never log or store a plaintext OTP outside the console dev mode log; never return a code in an API response; fixed error wording; no PAN or CAS password column;
`backend/evals/holdout.jsonl` untouched; `schema.d.ts` untouched (hand-written auth types); landing copy passes the advice-wording scan and stop-slop.
