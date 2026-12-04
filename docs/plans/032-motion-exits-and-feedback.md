# 032 Motion: exits, disclosures, press feedback

Source: `find-animation-opportunities` pass, 2026-12-04. Skills used: emil-design-eng, animate, animation-vocabulary, apple-design.
Frontend only, no backend change, no numbers touched. The existing motion system (`panels.css`) stays; this fills gaps.

## Gate result (frequency, purpose)
| # | Surface | Frequency | Purpose | Change |
|---|---|---|---|---|
| 1 | Notice bar, Copilot, Profile, Log trade | Occasional | Spatial consistency | Exit retraces the entrance, 180 ms, `--ease` |
| 2 | `details` disclosures | Occasional | State indication | `::details-content` block-size + opacity, 200 ms |
| 3 | Pressable controls with no press state | Tens/day | Feedback | `:active` scale 0.97, 120 ms |
| 4 | Glossary pop (`.term-pop`) | Occasional | Spatial consistency | scale 0.96 from the trigger corner, 140 ms |
| 5 | Set-up path step turns done | Rare | Delight | node pop 0.85 to 1, 240 ms, only on the change |
| 6 | Log trade success mark | Occasional | Feedback | settle 0.9 to 1 with fade, 200 ms |

## Rules kept
- Exits use the Web Animations API through `shared/ui/exitMotion.ts`. No WAAPI, or reduced motion (profile switch or OS): close at once.
- New CSS sits inside `:root:not([data-motion="reduce"])`; transform and opacity only (block-size only for disclosures, behind `@supports`).
- No keyboard-initiated animation added: Esc still closes, now through the same exit (it was already an overlay close, not a 100+/day action).
- Not touched: chart draw-ins (700 to 900 ms, over budget, owner decision), count-ups, search, rail navigation.

## Verification
tsc, eslint, vitest (existing tests untouched: jsdom has no WAAPI so exits are immediate), build, detector, then one browser pass with 4x slow motion.
