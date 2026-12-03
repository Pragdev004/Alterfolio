# Spec 014: data gaps, corporate actions, Nifty 50 baseline

Status: Steps 2-5 built and committed. Open: API-built config, real corporate-action data. Decisions D1-D5 are in
`docs/plans/014-data-gaps-corporate-actions.md`. Where this file differs from the plan, this file wins.

## As built
- Task 1: sector map and index memberships from niftyindices CSVs (`services/sector_map.py`, `1eb8c8a`).
- Reference data (`e14a5e7`): `backend/data/reference/` is gitignored; `scripts/fetch_reference.py` downloads and validates the
  six constituent lists as `ind_<index>list_<date>.csv`. Never run by tests. No committed fixture: tests write their own CSVs.
  Old copies remain in git history (scrub is an owner decision).
- Nifty 50 (`d8eedf5`): `nifty50_membership(sector_map, applies_from)` returns `Membership` intervals plus a note. It is ONE
  snapshot applied from `applies_from` with no end date, so it is not point-in-time; the note and `AnalysisConfig.nifty50_note`
  say so and go into provenance (`nifty_membership_note`). A file without exactly 50 members raises. Before `applies_from`
  luck stays Unavailable (`NO_MEMBERSHIP`). Wired in `scripts/demo_real.py` only: the API builds an empty `AnalysisConfig()`.
- Corporate actions (`aae31ad`): `domain/corporate_action.py` (`CorporateAction`, split or bonus, exact `quantity_multiplier`
  > 1, effective from 00:00 IST of the ex-date). `services/holdings.py` scales quantity, keeps total cost, derives average cost.
  A result that is not whole shares raises `CorporateActionError` (never rounded). `fold_ledger(as_of=)` ignores actions not yet
  effective. Matching is by ISIN holding key, so NSE and BSE listings adjust once; legacy NULL-ISIN holdings are not adjusted.
  Source: `config/ledger_corporate_actions.toml` (a separate file from the review register, deviating from plan D4; strict loader
  `load_ledger_actions`). Loaded for real server runs only; injected sessions (tests) get none. The file ships empty.

- Declared units (step 5): `BehaviourProfile.metric_units` (new field with default `()`, so `supporting_metrics` pairs are
  unchanged) is set by `quant/bias_cost/profile.py` `METRIC_UNITS`: four counts, `pgr_minus_plr` as `percentage_points`.
  `domain/display.format_metric` builds the `display` ('12', '+12.50 pp', 'Unavailable'); an undeclared metric stays `unitless`.
  The owner approved changing ONE assertion in `test_biases_three_kinds_profile_and_unitless_metrics` (the name is unchanged).
  The frontend prints the raw unit token; readable labels and fixture re-recording are a follow-up.

## Not built
- API-built `AnalysisConfig` (universe, Nifty 50, alternatives, reviewed windows) from files.
- Real corporate-action data (needs the NSE corporate-actions list) and price adjustment in the analyses.
