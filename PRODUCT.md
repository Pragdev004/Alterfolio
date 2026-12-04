# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Vite + React + TypeScript in `frontend/` (TanStack Query, React Router, vitest, Phosphor icons); design notes in `docs/design/013-frontend-design.md`; the visual system is in `DESIGN.md`.

## Users
A retail Indian investor (NSE/BSE equities and ETFs, INR) reviewing their own past trades, mostly at a desktop in a
deliberate evening or weekend session. Confirmed 2026-10-18: desktop first, phone a readable fallback, English only.

## Product Purpose
Tell the investor whether each of their decisions looks like skill or luck, measure the cost of their behaviour, and
prove no hindsight was used. Every number comes from deterministic backend code; AI only explains. Educational, not
financial advice; no profitability claims, no BUY/SELL wording.

## Positioning
Honest by construction: values the data cannot support are shown as "Unavailable" with the reason, never as 0; small
samples say "X of N trips needed"; luck results are labelled heuristic; alternatives are same-sector or same-universe,
never predictions.

## Operating Context
Single local user. Tradebooks can be uploaded in any order; a sell with no earlier buy yet is kept and flagged. Analysis runs for a sealed as-of day (yesterday IST at the latest).
The backend formats every number; the frontend renders `display` strings and never formats or computes.

## Capabilities and Constraints
Specs: `docs/specs/013-frontend.md`, `docs/specs/013a-analysis-read-api.md`. Four destinations: Overview (holdings pie, glance row, checklist, history, charges, net worth, P&L, cashflow), Holdings & Habits (holdings, where trades went wrong,
trip list, trip detail, behaviour costs, checklist), Statements & Privacy (registry, typed balances, CAS import), Add Trades (tradebook upload and the Log trade dialog), plus a Copilot drawer (ask-the-analyst).
WCAG AA. A trade can be logged by hand (typed fees are used as entered, not estimated); balances for non-trade sources are typed, dated and labelled as entered. PAN is kept masked only.

## Brand Commitments
The feeling to leave: "honest, calm, nothing hidden". Never casino, never hype.

## Evidence on Hand
The repository specs and `DESIGN.md`; no logo or testimonials exist.
