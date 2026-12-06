# Alterview: one calm front door for portfolio and assets (design)

Status: approved by the owner 2026-12-04 ("Approach A"). Frontend only. Not committed.

## Goal
A finance beginner opens Alterfolio and meets one place, **Alterview**, that says what it is, shows what they own and what it has
cost, and explains every technical word on demand. The verified ledger and audit engine are unchanged. No new numbers, no
buy/sell advice, and a missing value stays `Unavailable` with the server's reason, now with one next step.

## Scope decisions (owner)
- Alterview = today's Overview (view **Portfolio**) + today's Holdings (view **Assets**).
- Trips and Costs move to their own destination, **Habits**.
- Approach A: rename and regroup in place. All URLs and the backend stay as they are (`/overview`, `/sources` and `/audit` are both
  screens and API paths, so routes must not move).
- Out of scope: backend, API schemas, `schema.d.ts`, `backend/evals/holdout.jsonl`, commits and pushes.

## Audit: what a beginner meets today
1. Opaque Overview chapter headlines ("What it shows. What it costs." holds the set-up steps).
2. On Holdings the list sits below a prices strip, the audit summary and the trouble card; the table has seven jargon columns.
3. Two rail doors for one idea; "Holdings & Habits" bundles Holdings, Trips and Costs.
4. Jargon in plain text: "Realized, after estimated charges", "Credits (sells)", "Trading cashflow".
5. Unavailable states give the reason but no next step.

## Design
1. **Navigation.** `DESTINATIONS` in `app/AppShell.tsx`: *Alterview* (`/overview`, `/holdings`, `/audit`; tabs Portfolio, Assets) and *Habits*
   (`/trips`, `/costs`; tabs Trips, Costs). `/audit` stays with Alterview because it renders the Assets screen.. Sub-navigation is the existing `subnav`. Routes in `app/router.tsx` unchanged.
   The Portfolio `h1` reads "Alterview" and states its purpose in one line (own trades, educational, not advice).
2. **Portfolio headlines in plain words.** Static copy only: "Your next steps", "Is your history complete?", "Ask about any
   number", "Where your money went, and what it cost", "Every figure, if you want the detail".
3. **Assets list first.** The holdings table comes before the audit summary and the trouble card; those two sit in an
   open-by-default "Checks on what you hold and where trades went wrong" `<details>` (open so the trades that went wrong stay one scroll away). Column heads carry a `TermHint` with a plain-word definition.
4. **Jargon behind details.** In "Show every figure" labels become plain phrases with a `TermHint` on the technical term; evidence
   stays in `<details>` rows (existing `.more` and `InsightRow`). New glossary entries live in `shared/glossary.ts`.
5. **Calm Unavailable states.** The server's reason is printed as sent. A small shared component adds one fixed action beside it:
   Retry prices, Upload a tradebook, Log a trade, Review sources. The UI never formats or computes a number.

## Rules kept
`noFormatting` lint test and the advice-wording regex test stay green; contrast pairs in `tokens.test.ts` unchanged; new copy has no
BUY/SELL, no target, no prediction wording; every new control is keyboard reachable and 24px or more.

## Tests (first in each slice)
Changed on purpose to the new labels: `AppShell.test.tsx`, `NoticeBar.test.tsx`, `Preferences.test.tsx`, `OverviewScreen.test.tsx`,
`Guide.test.tsx`, `Chapters.test.tsx`, `LogTrade.test.tsx`, `e2e/live.spec.ts` (edited, not run: no browser binary). New tests for the
Habits destination, the Assets order, the glossary hints and the next-step component.

## Verification
`npx tsc --noEmit`, `npx eslint src`, `npm test -- --run`, `npm run build`, the Impeccable detector; report exact pass, skip and fail
counts and what stays unverified (Playwright, real-ledger look, motion feel).
