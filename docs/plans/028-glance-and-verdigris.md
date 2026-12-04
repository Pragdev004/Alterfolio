# 028 Glance row and the verdigris palette

Frontend only. Builds on 027. No backend or API change. Not committed.

## Palette: "verdigris"
Violet is replaced by ink-teal to emerald, with a warm sand accent for charts. Dark: accent #4fd1b8 on #0f2f2c wash; hero gradient #0b2d33 to
#101517. Light: accent #0f766e on a #d9f2ec wash; hero #d9f2ec to #f6faf7. The Ask chapter runs #0a3a40 to #137a5e with white text (above 4.5:1).
Chart colours c1..c7 are now teal, sand, blue, olive, terracotta, slate, clay (no pink). `tokens.test.ts` (74 AA checks) passes for both themes.

## Glance row (`features/overview/Glance.tsx`)
Five pictures under the hero, each with an Open link to its detail:
set-up path (three steps on a line), history line (covered solid, missing hatched, counts), charge mix (ring plus the three largest parts),
checks (one tick per result, three counts), habit costs (bars). Shapes come from `shares`, `signedFractions` and `timeline`; every label and
figure is the server's. Unavailable states give the server's reason and a next step.

## Less reading
The one-line plain summaries under card titles stay in the page for screen readers but are visually hidden inside chapters. The hero's generic
sentence is gone (your own investor label still shows). Chapter lead paragraphs were cut. The trust band moved below the money chapters.

## Removed
Floating hero chips: they covered text inside the hero card, and the same facts are in the glance row.
