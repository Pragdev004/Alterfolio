# 031 Audit fixes (adapt, harden, distill, extract, document, polish)

Frontend and docs only. Follows the `/impeccable audit` of 2026-12-04 (13/20). Not committed.

## Adapt
- **Sideways scroll (P1).** The check ticks reused the class `na`, a pill label with 8px padding, so 104 ticks pushed Overview ~1,390px wide (1,697px on a
  phone). Ticks are now `.tick.off`, 8px wide and wrapping; habit bars use `.hb-bar.none`.
- Tap targets: links and term buttons are at least 24px tall, 44px on touch (`pointer: coarse`); `viewport-fit=cover` and safe-area padding for the phone bar.

## Harden
- Text that is not drawn holds nothing you can tab to: `QuietPlain` / `TermsOff` contexts render term hints as plain words inside the hidden summary lines.
  The "What are statutory charges?" hint moved to a visible line on the charges card.
- Chart legend rows are plain list items (no tab stops). The search field gets a visible focus ring.

## Distill
Overview went from ~7,000px to ~5,700px: the hero chip, the duplicate set-up ring (and `ringDash`), the chapter labels, the closing banner and the
icon-and-text trust grid are gone; the notice now also names rejected rows; the full-figures section is a collapsible. The `h1` "Overview" is kept as a small label for structure.

## Extract
Brand colours, gradients, shadows, the page glow and the display serif are tokens in `tokens.css` (nine new contrast pairs in `tokens.test.ts`). Renamed
colliding classes: returns histogram `.ret-hist` (was `.hist`, shared with the luck histogram), `.trust-block` (was `.trust`), `.trip-dot` (was `.dot`).

## Document
`DESIGN.md` (north star "The Open Ledger") and `.impeccable/design.json` written; PRODUCT.md corrected for the stack, the four destinations and manual trade entry.

## Left as is
P&L bars can be 15px tall (a chart mark, also reachable by hover); some standalone links on Holdings are 20px tall; contrast of text over gradients checked by
calculation, not by the scan; Playwright specs not run.
