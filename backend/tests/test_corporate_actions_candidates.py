"""Feature 020 step 2: NSE records become reviewable candidates; nothing is applied. Offline, recorded-shape samples."""

import tomllib
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.corporate_actions_candidates import Candidate, classify, render_toml

AT = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
SRC = "nse:corporate-actions"


def rec(subject, isin="INE002A01018", ex="28-Oct-2024", symbol="RELIANCE"):
    return {"symbol": symbol, "isin": isin, "subject": subject, "exDate": ex}


def run(*records):
    return classify(records, source=SRC, fetched_at=AT)


def test_a_one_to_one_bonus_doubles_the_quantity():
    cands, reviews, _ = run(rec("Bonus 1:1"))
    assert [(c.kind, c.multiplier, c.ex_date) for c in cands] == [("bonus", Decimal("2"), date(2024, 10, 28))] and not reviews


def test_a_three_for_two_bonus_is_two_and_a_half():
    assert run(rec("Bonus 3:2"))[0][0].multiplier == Decimal("2.5")


@pytest.mark.parametrize("subject, expected", [
    ("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share", "10"),
    ("Face Value Split (Sub-Division) - From Rs 5/- Per Share To Rs 2/- Per Share", "2.5"),
])
def test_a_split_multiplier_is_old_over_new_face_value(subject, expected):
    assert run(rec(subject))[0][0].multiplier == Decimal(expected)


@pytest.mark.parametrize("subject", ["Demerger", "Scheme Of Arrangement And Amalgamation", "Spin-off of the cement business"])
def test_structural_actions_are_review_items_never_candidates(subject):
    cands, reviews, _ = run(rec(subject))
    assert cands == [] and len(reviews) == 1 and "cannot be derived" in reviews[0].reason


def test_dividends_rights_and_buybacks_are_counted_not_listed():
    cands, reviews, ignored = run(rec("Dividend - Rs 5 Per Share"), rec("Rights 1:4 at Premium Rs 100"), rec("Buy Back of Shares"))
    assert cands == [] and reviews == [] and ignored == 3


def test_unrecognised_text_is_a_review_item_not_a_guess():
    cands, reviews, _ = run(rec("Something entirely new"))
    assert cands == [] and reviews[0].reason.startswith("not recognised")


@pytest.mark.parametrize("record, why", [
    (rec("Bonus 1:1", isin=""), "ISIN"),
    (rec("Bonus 1:1", isin="BADISIN"), "ISIN"),
    (rec("Bonus 1:1", ex="not a date"), "ex-date"),
    (rec("Bonus 0:1"), "outside the range"),
    (rec("Bonus 1:0"), "outside the range"),
])
def test_bad_fields_are_reviewed_not_applied(record, why):
    cands, reviews, _ = run(record)
    assert cands == [] and why in reviews[0].reason


def test_duplicates_collapse_and_order_is_deterministic():
    a = run(rec("Bonus 1:1"), rec("Bonus 1:1"), rec("Bonus 1:1", isin="INE009A01021", symbol="INFY", ex="01-Jan-2024"))
    b = run(rec("Bonus 1:1", isin="INE009A01021", symbol="INFY", ex="01-Jan-2024"), rec("Bonus 1:1"))
    assert len(a[0]) == 2 and a[0] == b[0]
    assert [c.isin for c in a[0]] == sorted(c.isin for c in a[0])


def test_naive_fetched_at_is_rejected():
    with pytest.raises(ValueError):
        classify([], source=SRC, fetched_at=datetime(2026, 12, 3))


def test_rendered_file_is_valid_toml_with_provenance_and_is_not_an_action_file():
    cands, reviews, ignored = run(rec("Bonus 1:1"), rec("Demerger"))
    text = render_toml(cands, reviews, ignored=ignored)
    data = tomllib.loads(text)
    assert "action" not in data  # the fold reads [[action]] only
    c = data["candidate"][0]
    assert c["source"] == SRC and c["fetched_at"].startswith("2026-12-03") and c["multiplier"] == "2"
    assert data["review"][0]["reason"] and "NOT APPLIED" in text


def test_the_ledger_loader_ignores_the_candidates_file():
    from app.services import analysis_toml
    assert not hasattr(analysis_toml, "load_candidates")
    assert Path(__file__).resolve().parent.parent.joinpath("config", "ledger_corporate_actions.toml").exists()


def test_a_ratio_with_no_exact_decimal_form_is_reviewed_not_rounded():
    cands, reviews, _ = run(rec("Bonus 1:3"))  # holders end with 4/3 of their shares
    assert cands == [] and "not an exact decimal multiplier" in reviews[0].reason


def test_a_terminating_fraction_is_kept_exactly():
    assert run(rec("Bonus 1:4"))[0][0].multiplier == Decimal("1.25")
