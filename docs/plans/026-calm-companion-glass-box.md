# 026 Calm companion, glass-box truth

Frontend only. Builds on 022-025. No backend or API change. Not committed.

## Reading of MyFi (askmyfi.com) used here
Take: calm "companion" framing, low cognitive load, trust cues up front, an assistant that feels like the front door.
Beat: no black-box score (we show the evidence), no sales funnel (no commercial bias, local data, masked PAN).

## Built
- **Plain-word narrative** (`Narrative.tsx`): one sentence from server facts (trade count, missing date ranges, charges total, flagged
  checklist items); a missing fact is left out; no score, grade or verdict.
- **Display serif:** system stack only (Iowan Old Style, Palatino, Georgia), greeting only, no web font request. Same ink colour, so contrast is unchanged.
- **Trust line** (`app/TrustLine.tsx`): "Educational, not advice. Numbers come only from your ledger." plus a native "How numbers are made" note;
  on Overview and in the Copilot drawer. There is no separate glossary page, so the method notes are in place.
- **Insight rows** (`shared/ui/InsightRow.tsx`): label, status pill (icon and word), one-sentence meaning, native `details` evidence; used in the
  Overview checklist and the Holdings habit-cost card.
- **Ask about this** (`shared/ui/AskAbout.tsx`): on the checklist, charges, coverage and bias cards. Opens the Copilot with the card as a removable chip
  and two starter questions. Picking one fills the box; nothing is sent until Ask, and Preview shows the payload. The chip is context for the
  person; the server request is unchanged.
- **Accessibility:** motion switch beside the headline (same setting as the profile panel); skip link and `lang="en-IN"` already existed.
- **Calm failure screens:** a not-found page and an offline state with an icon, a plain explanation and one recovery action.

## Not done
Upload-screen coverage notices are not converted to insight rows (the existing gap accordion stays). No replay control for chart animation.
`lang` stays `en-IN` (a valid refinement of `en`). Playwright specs not run.
