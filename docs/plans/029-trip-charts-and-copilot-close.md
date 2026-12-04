# 029 Trip charts and a closable Copilot

Frontend only. Builds on 028. No backend or API change. Not committed.

## Copilot close
The drawer had no close control; only the sidebar button toggled it. It now has a sticky header with a Close button, Escape closes it
(`useDialog`: focus moves in, Tab stays inside, focus returns to the opener).

## Where trades went wrong (Holdings & Habits, id `trouble`)
With thousands of trades the list is unreadable, so the section shows the shape first and the worst trips second:
- **How trips ended:** a histogram of every closed trip's return with the zero line marked; losses hatched, others solid; counts of trips.
- **When they went wrong:** each trip a dot (across = close date, up and down = return). The worst eight are numbered links.
- **The trips that cost the most:** the same worst trips as a ranked list (numbers match the dots), each a link to the trip, with a bar sized
  against the worst. Ten shown, up to thirty on request, and a link to all trips.
- Overview has a small version ("How trips ended") that opens this section.

Returns are percentages with fees excluded, as the API states; trips have no rupee figure, so nothing here sums money. Positions come from
`spread`, `histogram`, `splitAtZero`, `worstBelowZero`, `along` in `shared/ui/geometry.ts`; every label is the server's text (a trailing note such
as "(fees excluded)" is trimmed for tight labels, the figure is untouched).

## Not done
No rupee-cost ranking per trade (the API has none). Habit-bias evidence is not tied to individual trades. Playwright specs not run.
