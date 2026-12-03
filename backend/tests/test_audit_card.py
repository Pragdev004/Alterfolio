"""Feature 018 step 4: GET /audit/card. Server-built, identifying nothing, with the disclosures that must travel with it."""

from fastapi.testclient import TestClient

from tests.test_analysis_api import ASOF, TRADED, TRADED_ISIN, USER_A, USER_B, make_app, seeded  # noqa: F401  (fixtures and helpers)
from tests.test_api_imports import post_csv
from tests.test_tradebook_import import csv_bytes, r


def card(client, **params):
    resp = client.get("/audit/card", params={"as_of": ASOF, **params})
    assert resp.status_code == 200, resp.text
    return resp.json()


def line(c, label):
    return next(x for x in c["lines"] if x["label"] == label)


def test_the_card_has_the_agreed_lines_and_the_disclosures(engine, seeded):
    c = card(TestClient(make_app(engine)))
    assert c["title"] == "Alterfolio audit" and c["footer"].startswith("Educational, not financial advice")
    assert [x["label"] for x in c["lines"]] == [
        "Behaviour archetype", "Disposition effect cost", "Chasing cost", "Overtrading cost", "Estimated statutory charges",
        "Realized profit after estimated charges", "Against same-sector random portfolios", "Against Nifty 50 random portfolios"]
    assert all(x["value"] for x in c["lines"])  # every line has a display string or the word Unavailable
    assert c["archetype"] == line(c, "Behaviour archetype")["value"].replace(" ", "_") or c["archetype"] == "Unavailable"
    assert any("heuristic" in d.lower() for d in c["disclosures"]) and any("rates" in d.lower() for d in c["disclosures"])


def test_an_unavailable_line_says_why_never_a_bare_zero(engine, seeded):
    c = card(TestClient(make_app(engine)))
    for x in c["lines"]:
        if x["value"] == "Unavailable":
            assert x["note"], x  # a reason always accompanies it
    assert line(c, "Estimated statutory charges")["value"] == "Unavailable"  # the test app has no rates file
    realized = line(c, "Realized profit after estimated charges")
    assert realized["value"] != "Unavailable" and realized["note"] == "Charges were provided with the trades."  # seeded trades carry theirs


def test_the_card_names_no_account_isin_symbol_or_pan(engine, seeded):
    text = TestClient(make_app(engine)).get("/audit/card", params={"as_of": ASOF}).text
    assert TRADED_ISIN not in text and "XXXXX" not in text
    for symbol in (TRADED if isinstance(TRADED, (list, tuple, set)) else [str(TRADED)]):
        assert str(symbol) not in text or len(str(symbol)) < 3


def test_an_empty_ledger_gives_an_all_unavailable_card_with_reasons(engine, session):
    c = card(TestClient(make_app(engine)))
    assert c["archetype"] == "Unavailable"
    for x in c["lines"]:
        if x["value"] == "Unavailable":
            assert x["note"], x
    assert line(c, "Behaviour archetype")["note"]


def test_the_card_is_user_scoped(engine, seeded):
    other = card(TestClient(make_app(engine, user=USER_B)))
    assert other["archetype"] == "Unavailable"


def test_import_warnings_travel_with_the_card(engine, seeded):
    client = TestClient(make_app(engine))
    post_csv(client, csv_bytes(r(1, side="hold")))
    assert any("rejected at import" in d for d in card(client)["disclosures"])


def test_a_gap_is_cut_at_the_as_of_day_and_not_reported_before_it_exists(engine, seeded):
    client = TestClient(make_app(engine))
    post_csv(client, csv_bytes(r(1, ts="2026-01-05T09:30:00")))
    post_csv(client, csv_bytes(r(2, ts="2026-03-03T09:30:00")))
    gap = "No uploaded tradebook has trades dated between"
    assert not any(gap in d for d in card(client, as_of="2026-01-05")["disclosures"])  # nothing is missing yet on that day
    cut = [d for d in card(client, as_of="2026-01-20")["disclosures"] if gap in d]
    assert cut and "6 Jan 2026 and 20 Jan 2026" in cut[0]  # dates after the viewed day are ignored
    full = [d for d in card(client, as_of="2026-03-20")["disclosures"] if gap in d]
    assert full and "6 Jan 2026 and 2 Mar 2026" in full[0]
