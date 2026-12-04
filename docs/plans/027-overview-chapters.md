# 027 Overview as chapters

Frontend only. Builds on 022-026. No backend or API change. Not committed.

## Why
The Overview still read as a standard dashboard of cards plus a yellow warning strip. The reference was the MyFi website: a story told in
large sections, one idea each, serif headlines, pill buttons, a floating hero. This pass rebuilds Overview that way, for Alterfolio's own content.

## Built (Overview only)
- **Chapters** (`Bands.tsx`, `styles/bands.css`; the class is `chapter` because `.band` was already the volatility SVG): hero, trust, "What it shows.
  What it costs." (checklist), "Every date, accounted for." (history), "Any number. One question away." (Ask), "Where it went. What it cost."
  (charges, audit readiness), "Every figure, as the server states it." (net worth, profit and loss, cashflow), questions, get started.
- **Hero:** eyebrow, a large serif greeting, the narrative sentence, two pill buttons, and the portfolio value card floating beside it with small
  fact chips (charges total, gaps) that appear only when the server sent the fact.
- **History line** (`HistoryStrip.tsx`) replaces the yellow bars: covered ranges are solid, missing ranges hatched, each a button. Selecting
  one says what it means and links to Upload. Rejected rows are one disclosure. A quiet chip in the hero names the problem and jumps there.
- **Examples:** starter questions in the Ask chapter, and a five-question FAQ written from how the product works. No invented figures or reviews.
- **Palette:** plum headlines and lavender wash in Light, deep plum in Dark; pill buttons use white on indigo (above 4.5:1).

## Not done
Other screens (Holdings, Trips, Costs, Sources, Upload) keep the previous card layout. The sidebar stays. Playwright specs not run.
