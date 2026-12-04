---
name: Alterfolio
description: A local-first ledger that shows an Indian retail investor what their trades really cost, with every number stated by the server and every gap named.
colors:
  canvas: "#0c0d0f"
  surface: "#151619"
  surface-sunk: "#1c1e22"
  ink: "#f2f4f7"
  ink-secondary: "#b9bfca"
  ink-tertiary: "#9aa1ae"
  rule: "#2b2d33"
  accent-verdigris: "#4fd1b8"
  accent-wash: "#0f2f2c"
  on-accent: "#04201b"
  brand-ink: "#d8f3ec"
  hero-deep: "#0b2d33"
  ask-deep: "#0a3a40"
  ask-emerald: "#137a5e"
  cta-teal: "#0b6b6e"
  sand: "#f2c879"
  signal-ahead: "#6ea8fe"
  signal-behind: "#f0a372"
  signal-hold: "#fbbf24"
  signal-ok: "#4ade80"
  canvas-light: "#f4f5f7"
  surface-light: "#ffffff"
  ink-light: "#0f172a"
  accent-light: "#0f766e"
  brand-ink-light: "#0a3b3f"
  hero-mint: "#d9f2ec"
typography:
  display:
    fontFamily: "Iowan Old Style, Palatino Linotype, Palatino, Book Antiqua, Georgia, serif"
    fontSize: "clamp(2.2rem, 4.4vw, 3.5rem)"
    fontWeight: 600
    lineHeight: 1.02
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Iowan Old Style, Palatino Linotype, Palatino, Book Antiqua, Georgia, serif"
    fontSize: "clamp(1.9rem, 3.6vw, 3rem)"
    fontWeight: 700
    lineHeight: 1.08
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Source Sans 3 Variable, Source Sans 3, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
  body:
    fontFamily: "Source Sans 3 Variable, Source Sans 3, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Source Sans 3 Variable, Source Sans 3, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
rounded:
  control: "12px"
  card: "20px"
  section: "32px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  xxl: "48px"
components:
  button-primary:
    backgroundColor: "{colors.cta-teal}"
    textColor: "#ffffff"
    rounded: "{rounded.pill}"
    height: "52px"
    padding: "0 26px"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.brand-ink}"
    rounded: "{rounded.pill}"
    height: "52px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "24px"
  status-pill:
    backgroundColor: "{colors.surface-sunk}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
---

# Design System: Alterfolio

## Overview

**Creative North Star: "The Open Ledger"**

Alterfolio is a ledger that keeps its books in the open. Every figure is the server's own text, every missing value says "Unavailable" with the reason, and every gap in the record is drawn, not hidden. The interface is calm because nothing in it is trying to persuade: it shows, then gets out of the way. Density is moderate; the one thing worth looking at on a screen gets size and a lift, the rest sits on quiet layers.

It borrows the warmth of a modern consumer-finance site (large serif headlines, pill buttons, generous rounded sections) and refuses its habits: no scores, no grades, nothing to sell, no advice wording. Dark is the default and light is an equal theme, not an afterthought.

**Key Characteristics:**
- Serif headlines over a humanist sans body; numbers in tabular figures.
- Status is always an icon plus a word. Colour never carries meaning alone.
- Depth is tonal layering; only the hero and the notice bar lift strongly.

## Colors

A deep ink-teal canvas in dark, a pale mint wash in light, with one verdigris accent and four quiet signal colours.

### Primary
- **Verdigris** (#4fd1b8 dark, #0f766e light): the accent: active navigation, links, selected switches, covered ranges, the first chart series.
- **Pill Teal** (#0b6b6e to #0f7f66): the gradient on primary pill buttons only; white text on it passes 4.5:1.

### Secondary
- **Sand** (#f2c879 dark, #b7791f light): the second chart series and a warm counterweight; never a button or a brand surface.

### Neutral
- **Ink Canvas** (#0c0d0f) and **Card Charcoal** (#151619): page and card surfaces in dark. **Paper** (#f4f5f7) and white in light.
- **Ink** (#f2f4f7 / #0f172a), **Ink Secondary** (#b9bfca / #475569), **Ink Tertiary** (#9aa1ae / #586678): text roles, each at 4.5:1 or better on its surface.
- **Rule** (#2b2d33 / #d9dee6): hairlines and tracks.

### Signals
Ahead (#6ea8fe blue), Behind (#f0a372 orange), Hold (#fbbf24 amber, the "needs a look" flag), OK (#4ade80 green, verified). Each has a wash for fills.

### Named Rules
**The Words-With-Colour Rule.** A status is an icon and a word first; colour only repeats it. A pill without an icon and text is a defect.
**The Verdigris Once Rule.** Verdigris marks the one thing that is active or selected in a group. If two things are verdigris, one of them is wrong.
**The One Source Rule.** Every colour, gradient and shadow is a token in `tokens.css`. A hex literal in a component stylesheet is a bug.

## Typography

**Display Font:** a system serif stack (Iowan Old Style, Palatino, Georgia). **Body Font:** Source Sans 3 Variable, bundled with the app. 

**Character:** a literate serif for the few headlines that set the tone, over a plain humanist sans for everything you read twice.

### Hierarchy
- **Display** (600, clamp 2.2 to 3.5rem, 1.02, -0.025em): the greeting only.
- **Headline** (700, clamp 1.9 to 3rem, 1.08, -0.02em): one per section; it carries the section, with no label above it.
- **Title** (700, 1.125rem): card titles.
- **Body** (400, 0.9375rem, 1.5): running text, 65 to 75ch.
- **Label** (600, 0.75rem): captions, axis ends, status text. Numbers use tabular figures everywhere.

### Named Rules
**The No-Request Rule.** The app asks no outside server for a font or anything else. The display serif is a system stack for that reason, so it renders with each platform's own serif.
**The Server's Voice Rule.** The interface never rounds, formats or computes a figure. It places a mark from the value and prints the server's `display` text beside it.

## Layout

A labelled sidebar (220px, 72px when collapsed, a labelled bottom bar on phones) beside a single scrolling column. Overview is a story in rounded sections: a hero with the holdings pie, a glance row of five small pictures, then detail. Sections are 32px radius with `clamp(24px, 4vw, 56px)` padding; inside them a 12-column bento grid with 16px gaps. Breakpoints are content-driven: 1099px (rail to icons), 899px (stack the hero), 699px (bottom bar, single column). A notice bar floats over the page top for the first look each time the app opens, and closes.

## Elevation & Depth

Tonal layering first: canvas, card and sunk surfaces differ by a few percent of lightness. Shadows are soft and offset, never hard blocks. **One lift:** the hero pie and the notice bar use the strong shadow (0 30px 70px at 24% teal-black); ordinary cards use a faint one (0 10px 36px at 10%). Pill buttons carry a small coloured glow.

### Named Rules
**The One Lift Rule.** At most one strongly lifted object per screen region. If everything floats, nothing does.

## Shapes

Three radii, one family: controls 12px, cards 20px, sections 32px, and full pills for buttons, chips and switches. Charts use rounded bar tops and round dots; ranges on a timeline are rounded bars; losses are hatched, never only coloured.

## Components

### Buttons
- **Shape:** full pill (999px), 52px tall, 44px on touch for small controls.
- **Primary:** teal gradient, white 700 text, a faint inner highlight and a teal glow. Hover brightens 8% and lifts 1px; active presses to 98%.
- **Ghost:** transparent with a 1.5px currentColor border in brand ink.

### Cards / Containers
- **Corner Style:** 20px. **Background:** surface charcoal or white. **Border:** a 6% hairline in dark. **Padding:** 24px. No card inside a card.

### Status pill
Icon and word, 13px, pill radius, on a wash of the signal colour. Four tones: OK, flag, info, muted.

### Insight row
A label, a status pill, one sentence, and a native `details` evidence panel; actions sit outside the summary.

### Charts
Donuts for shares (the holdings pie, the charge mix), a line of dates for history (solid covered, hatched missing), a histogram and a numbered dot plot for trip returns, bars for habit costs. Every one has a text label for assistive tech and the server's words beside it.

### Navigation
Rail links have a round icon chip, the open page's chip filled verdigris. Labels never collapse on desktop unless chosen.

## Do's and Don'ts

### Do:
- **Do** name the gap: "Unavailable" plus the reason, and the next step when there is one.
- **Do** put every new colour, gradient and shadow in `tokens.css` and add a contrast pair to `tokens.test.ts`.
- **Do** prefix new component classes so they cannot collide (`.band` and `.na` already did once).
- **Do** keep tap targets 24px or more, 44px on touch.

### Don't:
- **Don't** put a label or kicker above a section headline.
- **Don't** repeat a fact in more than one place on a screen.
- **Don't** show a score, grade, target price or BUY/SELL wording.
- **Don't** hide text that holds a control; if it is not drawn it must hold nothing you can tab to.
- **Don't** use gradient text, hard offset shadows, or colour alone for meaning.
