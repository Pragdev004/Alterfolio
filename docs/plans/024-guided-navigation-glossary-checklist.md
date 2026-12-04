# 024 Guided navigation, plain-English glossary, portfolio checklist

Frontend only. No backend route, schema or contract changes. Builds on 022 (bento) and 023 (themes, profile, Log trade, motion).

## Outcome
A first-time investor can tell where everything is, what each term means, and what to do next, without reading documentation.

## Scope
1. **Labeled sidebar.** 220px expanded (default), 72px collapsed (remembered in `localStorage` `alterfolio.sidebar`), icons-only with tooltips on
   tablet, labeled bottom bar on phones. Labels: Overview, Holdings & Habits (`/audit`), Statements & Privacy (`/sources`), Add Trades (`/upload`);
   a "Log trade" call to action; a Copilot button named "Ask About Your Numbers". Each link carries a one-line hint.
2. **Glossary.** `shared/glossary.ts` (realized, unrealized, charges, corporate actions, 10Y G-Sec, Graham-Buffett, skill vs luck, bias, CAS) and a
   reusable `TermHint` popover (button, `aria-expanded`, `aria-describedby`, Esc and outside click close). Every major card gets a one-line `plain` summary.
3. **Portfolio checklist.** `NextSteps` replaces the static orientation banner on Overview. Steps come from API state only: no trades, coverage gaps,
   rejected rows, no CAS statement, then process observations (charges total, flagged checklist items, measured habit costs) with deep links to the exact card.
4. **Hero and empty states.** The headline value leads, the after-charges result sits beside it. Unavailable values give a plain reason and a next action;
   bank and NBFC cash-flow checks say "Normal for banks and NBFCs". Pills carry an icon as well as colour.
5. **Hash links.** `useHashScroll` scrolls to the card a link names.

## Rules kept
No number is computed or formatted in the UI. No BUY/SELL, price target or prediction wording. No invented metrics. `backend/evals/holdout.jsonl` untouched.

## Tests
`Guide.test.tsx` (glossary, advice-wording scan on the new copy, checklist states, Unavailable states, pills, sidebar, hash scroll), `AppShell.test.tsx`,
`tokens.test.ts` (AA contrast, dark and light). Gates: typecheck, lint, Vitest, build.

## Open
Playwright specs not run (no browser binary). `schema.d.ts` is stale (pre-existing).
