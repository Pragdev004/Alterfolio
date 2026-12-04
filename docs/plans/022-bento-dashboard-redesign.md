# Plan 022: Dark bento dashboard redesign (frontend only)
Status: BUILT locally, awaiting owner review in the browser. Not committed. Owner request 2026-12-04. Supersedes the visual
direction in `docs/design/013-frontend-design.md` sections 2 and 3 (see its section 9). Backend, API schemas and rules are untouched.

## Goal
Make the product's purpose clear on first open, and move every screen to one dark bento system: `#0C0D0F` canvas, `#151619` cards,
20px radius, 1px `rgba(255,255,255,0.06)` border, periwinkle `#6EA8FE` accent, mint `#4ADE80` verified, amber `#FBBF24` flags.

## Rules that do not move
1. The frontend renders server `*_display` strings and never formats or computes a number (`shared/noFormatting.test.ts` enforces it).
   Geometry may read a `value` to place a mark, never to print it.
2. A missing value is the word Unavailable plus the server's reason. No placeholder numbers, no invented scores.
3. No BUY/SELL wording, no price targets, no advice. The Copilot copy says so.
4. `tabular-nums` on every figure, date and count. Keyboard `g` chords keep working. WCAG AA contrast is asserted in `tokens.test.ts`.

## What the API can and cannot feed (checked against `schema.d.ts`)
| Requested widget | Source | Decision |
|---|---|---|
| Net value, realized, unrealized | `GET /overview` | Shown with the server's displays. |
| 1M / 6M / 1Y / ALL performance bars | no period history endpoint | Bars show the lifetime parts the API has (realized before charges, after charges, unrealized). 1M/6M/1Y are disabled with the reason. |
| Coverage calendar, gaps, rejected rows | `GET /imports/status` | Timeline drawn from `coverage` and `gaps` dates; counts are the server's. No coverage percentage: the API sends none. |
| Charges donut | `GET /portfolio/charges` totals | Segments are the seven charge parts; centre is `total_display`. |
| Ledger Integrity score | none | No invented score. The meter shows checklist `passed / flagged / unavailable` counts from `/api/fundamentals/audit`. |
| Corporate actions applied rows | no endpoint | Row reads Unavailable with the reason. Nothing is hardcoded from the owner's holdings. |
| 10Y G-Sec 7.30% | `benchmark_yield` metric on the earnings-yield check, else `benchmark_text` | Value shown only when a holding carries it; otherwise the server's sentence. |
| Copilot card | existing `useCopilotAsk` / `useCopilotPreview` | Same endpoints, same consent rules, nothing sent without a click. |

## Build order
1. Tokens (dark default, light kept as `data-theme="light"`), base, bento primitives (`shared/ui/bento.tsx`), Phosphor icons.
2. Shell: 72px icon rail with tooltips, header (page title, search pill, trust pill), dismissible orientation strip.
3. Overview bento (hero, coverage, Copilot, donut, health).
4. Upload and Coverage, Audit and Holdings, Sources and CAS Vault restyled onto the same cards.
5. Tests: update only what asserts the old navigation or old shell. Verify typecheck, lint, Vitest, build, and the rendered result.

## Out of scope
New endpoints, a performance history, a light/dark toggle UI, any backend or schema change.
