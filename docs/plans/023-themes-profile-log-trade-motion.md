# Plan 023: Light and dark themes, user panel, Log trade, scroll motion (frontend only)
Status: BUILT locally, awaiting owner review in the browser. Not committed. Owner request 2026-12-04, on top of plan 022.
No backend code, API schema or ledger rule changed. The plan was written after the build; the owner's brief was the specification.

## What was built
1. **Themes.** `data-theme` on `<html>`: dark (default) and light (`#F4F5F7` canvas, `#FFFFFF` cards, `rgba(15,23,42,.08)` borders, slate `#0F172A` type,
   blue, emerald and amber accents). Header toggle and the profile panel (Dark, Light, System). An inline script in `index.html` applies the saved
   theme before first paint. `tokens.test.ts` asserts WCAG AA for every text and mark pair in both palettes (70 checks).
2. **User panel.** Avatar and name pill in the header opens a slide-over: display name, investor label, avatar initials, theme, reduced motion,
   default landing view, and a read-only trust summary (rates date, 10Y G-Sec, masked PAN, a note that a CAS password is never kept).
   Stored in `localStorage` (`alterfolio.profile`) only; every field is validated on read. It never holds a PAN, a password or a ledger figure.
3. **Log trade.** A dialog from the header and from Overview and Audit & Holdings. It uses the existing `POST /trades` (`ledger.record`): same
   limits, oversell refusal and corporate-action fold as any typed trade. Success refetches `overview`, `portfolio`, `analysis`, `fundamentals`,
   `trades`, `imports` and `sources`. CSV and CAS uploads are unchanged and are described as optional bulk imports.
4. **Motion.** Staggered card reveals (IntersectionObserver, opacity and transform only), header elevation and blur from a sentinel, a scroll-linked
   progress bar (CSS `animation-timeline`, absent where unsupported), charts that draw in and replay when a figure changes, page and drawer
   transitions. No animation library was added. Reduced motion is honoured from the profile switch and from the operating system.

## Decisions to know
- **Typed trades are not charge-estimated.** The ledger records manual rows with `charges_provided=true` (owner decision OPEN-4, 3a), so fees are used
  as typed (blank means 0). Statutory charges are estimated only for imported rows that carried no fees. The dialog says so. Changing this is a
  ledger-semantics decision, not a UI one.
- **Dates.** The dialog sends the chosen day at 04:00 UTC (09:30 India); the server stores it as sent.
- **No number is animated by counting.** The frontend never formats or computes a number, so figures fade in instead of counting up.

## Verification
Vitest (including new preference, dialog and reveal tests), typecheck, lint, build and the backend suite. Playwright specs were not run (no browser).
