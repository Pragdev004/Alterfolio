"""Feature 019 step 3: the digital_auditor tool and its routing."""

from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.analyst.classify import classify
from app.api.copilot_tools import auditor_caveats, digital_auditor_tool
from app.services.charges_config import ChargesConfig
from app.services.ledger import LedgerService
from app.services.tradebook_import import TradebookImportService
from tests.conftest import USER_A, USER_B
from tests.test_analysis_api import ASOF, make_app, seeded  # noqa: F401  (fixtures)
from tests.test_charges import CFG
from tests.test_tradebook_import import csv_bytes, r

AS_OF = date(2025, 4, 1)


@pytest.fixture
def world(session, clock, id_factory):
    ledger = LedgerService.for_session(session, clock=clock, id_factory=id_factory)
    importer = TradebookImportService.for_session(session, clock=clock, id_factory=id_factory)

    def tool(config=CFG, user=USER_A, as_of=AS_OF):
        return {f.name: f for f in digital_auditor_tool(ledger=ledger, importer=importer, charges_config=config)(user, as_of)}

    def upload(*rows, user=USER_A):
        return importer.import_tradebook(user_id=user, file_name="f.csv", content=csv_bytes(*rows))
    return tool, upload


def test_an_empty_ledger_is_zero_counts_and_unavailable_money(world):
    tool, _ = world
    facts = tool(config=None)
    assert facts["audit.effective_trades"].value == "0" and facts["audit.unmatched_sells"].value == "0"
    assert facts["charges.estimated_total"].value == "Unavailable" and facts["charges.share_of_turnover"].value == "Unavailable"
    assert all(f.source == "digital_auditor" and f.as_of == AS_OF for f in facts.values())


def test_counts_and_charge_leakage_come_from_the_ledger_and_the_rates(world):
    tool, upload = world
    upload(r(1, qty="10", price="100", ts="2025-03-03T09:30:00"), r(2, side="sell", qty="4", price="120", ts="2025-03-04T09:30:00"))
    facts = tool()
    assert facts["audit.effective_trades"].value == "2" and facts["audit.unmatched_sells"].value == "0"
    assert facts["charges.estimated_total"].unit == "INR" and facts["charges.estimated_total"].value != "Unavailable"
    assert facts["charges.share_of_turnover"].unit == "RATIO" and facts["charges.share_of_turnover"].value != "Unavailable"


def test_every_fact_is_a_number_or_unavailable(world):
    tool, upload = world
    upload(r(1, qty="10", price="100", ts="2025-03-03T09:30:00"))
    for name, fact in tool().items():  # `Fact` refuses anything else; this pins that the auditor never needs text facts
        assert fact.value == "Unavailable" or fact.value.replace(".", "", 1).isdigit(), name


def test_assumptions_and_rates_confidence_travel_as_caveats():
    unverified = auditor_caveats(CFG)
    assert any("not contract note figures" in n for n in unverified) and any("not verified" in n for n in unverified)
    assert any("verified on 1 Dec 2026" in n for n in auditor_caveats(ChargesConfig(CFG.periods, date(2026, 12, 1), "owner")))
    assert any("No statutory rates are configured" in n for n in auditor_caveats(None))


def test_an_unmatched_sell_and_rejected_rows_are_counted(world):
    tool, upload = world
    upload(r(1, side="sell", qty="5", price="100", ts="2025-03-03T09:30:00"), r(2, side="hold", ts="2025-03-03T09:31:00"))
    facts = tool()
    assert facts["audit.unmatched_sells"].value == "1" and facts["audit.rejected_import_rows"].value == "1"


def test_a_hole_between_uploads_is_one_coverage_gap(world):
    tool, upload = world
    upload(r(1, ts="2025-01-05T09:30:00"))
    upload(r(2, ts="2025-03-03T09:30:00"))
    assert tool(as_of=date(2025, 4, 1))["audit.coverage_gaps"].value == "1"


def test_trades_dated_after_the_as_of_day_never_change_a_trade_based_fact(world):
    tool, upload = world
    upload(r(1, ts="2025-03-03T09:30:00"))
    trade_facts = lambda facts: {k: v.value for k, v in facts.items() if k != "audit.coverage_gaps"}  # noqa: E731
    before = trade_facts(tool(as_of=date(2025, 3, 10)))
    upload(r(2, side="sell", qty="99", ts="2025-06-01T09:30:00"), r(3, ts="2025-07-01T09:30:00"))  # later trades, later file
    after = trade_facts(tool(as_of=date(2025, 3, 10)))
    assert before == after and before["audit.effective_trades"] == "1" and before["audit.unmatched_sells"] == "0"


def test_a_gap_is_cut_at_the_as_of_day_and_says_nothing_about_later_trade_content(world):
    tool, upload = world
    upload(r(1, ts="2025-03-03T09:30:00"))
    assert tool(as_of=date(2025, 3, 10))["audit.coverage_gaps"].value == "0"
    upload(r(2, ts="2025-06-01T09:30:00"))  # a later file shows nothing covers Mar 4 onward: completeness, not trade data
    assert tool(as_of=date(2025, 3, 10))["audit.coverage_gaps"].value == "1"
    assert tool(as_of=date(2025, 3, 3))["audit.coverage_gaps"].value == "0"  # nothing is missing on or before the first covered day


def test_another_users_ledger_is_never_counted(world):
    tool, upload = world
    upload(r(1, ts="2025-03-03T09:30:00"))
    assert tool(user=USER_B)["audit.effective_trades"].value == "0"


# ---- routing ----------------------------------------------------------------------------------------------------------------

def test_an_audit_question_asks_for_the_whole_picture_in_fixed_order():
    assert classify("Please audit my ledger") == ("bias_cost", "luck_test", "digital_auditor")
    assert classify("How much did I pay in charges?") == ("bias_cost", "luck_test", "digital_auditor")
    assert classify("Is my data quality ok?")[-1] == "digital_auditor"


def test_existing_routing_is_unchanged_by_the_new_rules():
    assert classify("What is my bias cost?") == ("bias_cost",)
    assert classify("Am I lucky or skilled?") == ("luck_test",)
    assert classify("Hello there") == ("docs_only",)
    assert classify("Tell me about the company filing")[-1] == "fundamental_researcher"


def test_the_ask_route_answers_an_audit_question_with_the_auditor_facts(engine, seeded):
    client = TestClient(make_app(engine))
    body = client.post("/api/analyst/ask", json={"question": "Please audit my ledger", "as_of": ASOF}).json()
    assert body["provenance"]["intents"] == ["bias_cost", "luck_test", "digital_auditor"]
    assert "audit.effective_trades" in body["text"] and "charges.share_of_turnover" in body["text"]
    assert "not contract note figures" in body["text"] and "not configured" in body["text"] or "not verified" in body["text"] or "No statutory rates" in body["text"]
    assert any(c["ref"] == "digital_auditor" for c in body["citations"])
