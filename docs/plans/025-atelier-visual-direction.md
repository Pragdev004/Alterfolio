# 025 Atelier visual direction

Frontend only. Builds on 022-024. No backend or API change. Not committed.

## References studied (what to learn, not copy)
- **Bright AI dashboard image:** warm-neutral canvas, very large radii, round icon chips in the nav, one dark card carrying a progress ring
  ("75%, finish setting up"), a stacked segmented bar, tooltip charts, a large friendly greeting.
- **eloqwnt.com:** deep teal-ink gradient with fine grain, 80px display type at -1.6px tracking, uppercase eyebrows, underlined arrow link rows,
  one lime pill call to action, restraint.
- **MyFi (askmyfi.com):** a named insight beside each number, trust line under the hero, illustrative-data labels, native `details`.
- **CapCut link:** returned "Not Found" on 2026-12-04, so it was not used.

## Our direction: "ledger atelier"
Quiet, editorial, instrument-like. The ledger is the hero, so the surface is calm and the type is large. One dark object per screen
(the set-up ring), round icon chips for navigation, a tinted canvas with fine grain behind solid cards (contrast unchanged).

## The prompt (to build from)
Build on the existing Alterfolio frontend (themes, profile, Log trade, labeled sidebar, glossary, checklist). Do not change backend contracts,
`backend/evals/holdout.jsonl` or the no-advice rules, and do not commit until I review.
1. Atmosphere: tinted gradient canvas with fine grain, dark and light variants; cards stay solid; no motion added.
2. Display type: large tight greeting; keep one font family unless a serif passes contrast in both themes.
3. Sidebar: round icon chips, the open page's chip filled; collapsed and phone layouts unchanged.
4. Set-up ring: a dark pill with a ring and "N of 3 set up" drawn from real API state (trades recorded, history with no gaps or rejected rows,
   a statement added). A count, never a score; no performance claim.
5. Trust line: "Educational, not financial advice" under the greeting.
6. Not in this pass: a pinned-card chip in Copilot, a plain-word summary sentence, a serif display face, a stacked segmented bar.
Verify: typecheck, lint, Vitest, build, a browser look at both themes on a synthetic world.

## Built
`styles/atelier.css`, `features/overview/Readiness.tsx` (ring), `ringDash` in `shared/ui/geometry.ts`, trust line in `OverviewScreen.tsx`,
`Atelier.test.tsx` (4 tests). Skip link, `lang="en-IN"` and a not-found page already existed.
