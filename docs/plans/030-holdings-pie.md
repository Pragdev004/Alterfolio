# 030 What you hold, as a pie

Frontend only. Builds on 029. No backend or API change. Not committed.

The right side of the Overview hero is now a donut of the portfolio (`features/overview/HoldingsPie.tsx`, from `GET /portfolio/summary`).
- Slice size is each holding's share of the whole, drawn from its value (`shares`); the centre total, every legend amount and every name are the
  server's text. No percentage is printed (the UI does not format numbers), so size is read from the slice.
- A switch sizes the pie by **Market value** or **Amount invested**. Holdings with no price cannot be sized by market value, so the card says how
  many are left out and points to Amount invested; nothing is estimated.
- The six largest holdings are named; the rest are grouped as "N smaller holdings" by count only (no summed amount is shown).
- Hovering or focusing a legend row dims the other slices and shows that holding in the middle.
- The portfolio value and profit card moved to the top of the "Where it went. What it cost." chapter, full width.

Not done: no allocation by sector or asset type (the API sends neither on holdings); no percentage labels. Playwright specs not run.

## Addendum: notice bar
The one-sentence summary left the hero and became a floating notice (`app/NoticeBar.tsx`, text from `useNarrative` in `features/overview/Narrative.tsx`).
It appears over any screen each time the app is opened, with a "See the timeline" link when the history has gaps, and a Dismiss button. Closing it
lasts until the app is opened again; moving between screens does not bring it back. There is no login in the app, so "each time you log in" means each
time the app is opened or reloaded. Facts only, no advice wording; an empty ledger gets a short invitation.
