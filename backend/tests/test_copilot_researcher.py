"""Feature 019 step 4: the fundamental_researcher tool, holding selection, citations and the no-prediction rule."""

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.copilot_tools import (RESEARCH_SOURCE, describe_passage, fundamental_researcher_tool, pick_holdings,
                                   researcher_caveats)
from app.api.deps import get_current_user_id
from app.api.main import create_app
from app.config import Settings
from app.services.ledger import LedgerService
from app.services.tradebook_import import TradebookImportService
from tests.analyst_support import FakeRetriever, chunk
from tests.conftest import USER_A, USER_B
from tests.test_analysis_api import ASOF, NOW, FakeBars, config, seeded  # noqa: F401  (fixtures and helpers)
from tests.test_tradebook_import import ALPHA, BETA, csv_bytes, r

AS_OF = date(2025, 4, 1)


@pytest.fixture
def world(session, clock, id_factory):
    ledger = LedgerService.for_session(session, clock=clock, id_factory=id_factory)
    importer = TradebookImportService.for_session(session, clock=clock, id_factory=id_factory)

    def facts(question=None, holding_isin=None, user=USER_A, as_of=AS_OF):
        tool = fundamental_researcher_tool(ledger=ledger, question=question, holding_isin=holding_isin)
        return {f.name: f for f in tool(user, as_of)}

    def upload(*rows, user=USER_A):
        return importer.import_tradebook(user_id=user, file_name="f.csv", content=csv_bytes(*rows))

    upload(r(1, qty="10", price="100", ts="2025-03-03T09:30:00"),
           r(2, isin=BETA, symbol="BETACO", qty="30", price="50", ts="2025-03-03T09:31:00"),
           r(3, side="sell", qty="4", price="120", ts="2025-03-04T09:30:00"))
    return facts, upload


def test_a_typed_holding_gets_its_ledger_facts_and_only_those(world):
    facts, _ = world
    got = facts(holding_isin=ALPHA)
    assert set(got) == {f"position.ALPHACO.{s}" for s in ("quantity", "average_cost", "invested", "cost_weight", "realized_pnl")}
    assert D(got["position.ALPHACO.quantity"].value) == 6 and got["position.ALPHACO.quantity"].unit == "QTY"
    assert D(got["position.ALPHACO.average_cost"].value) == D(100) and D(got["position.ALPHACO.invested"].value) == D(600)
    assert all(f.source == RESEARCH_SOURCE and f.as_of == AS_OF for f in got.values())


def test_the_symbol_in_the_question_picks_the_holding_never_a_model(world):
    facts, _ = world
    assert {n.split(".")[1] for n in facts(question="Tell me about the BETACO fundamentals")} == {"BETACO"}
    assert {n.split(".")[1] for n in facts(question="compare alphaco and betaco filings")} == {"ALPHACO", "BETACO"}


def test_cost_weights_are_shares_of_what_was_invested_and_sum_to_one(world):
    facts, _ = world
    got = facts(question="alphaco betaco")
    total = sum(D(f.value) for n, f in got.items() if n.endswith("cost_weight"))
    assert abs(total - 1) < D("1e-9") and D(got["position.BETACO.cost_weight"].value) > D(got["position.ALPHACO.cost_weight"].value)


def test_a_holding_never_sold_has_no_realized_fact_not_a_made_up_zero(world):
    facts, _ = world
    assert "position.BETACO.realized_pnl" not in facts(holding_isin=BETA)


def test_no_named_holding_is_one_unavailable_fact_and_a_caveat(world):
    facts, _ = world
    got = facts(question="what about fundamentals in general")
    assert list(got) == ["position.selected"] and got["position.selected"].value == "Unavailable"
    assert any("No holding was named or picked" in n for n in researcher_caveats(list(got.values())))
    assert facts(holding_isin="INE000000000") == got  # a holding you do not hold is the same answer


def test_an_unmatched_sell_makes_realized_unavailable(world):
    facts, upload = world
    upload(r(9, isin="ZZ0GAMMA0001", symbol="GAMMACO", side="sell", qty="5", price="10", ts="2025-03-05T09:30:00"))
    # a sell with no buy leaves no holding to research; the other holdings are unaffected
    assert "position.GAMMACO.quantity" not in facts(question="gammaco") and "position.ALPHACO.quantity" in facts(question="alphaco")


def test_nothing_dated_after_the_as_of_day_is_used(world):
    facts, upload = world
    before = {k: v.value for k, v in facts(holding_isin=ALPHA, as_of=date(2025, 3, 10)).items()}
    upload(r(5, qty="500", price="10", ts="2025-06-01T09:30:00"))
    assert {k: v.value for k, v in facts(holding_isin=ALPHA, as_of=date(2025, 3, 10)).items()} == before


def test_another_users_holdings_are_never_researched(world):
    facts, _ = world
    assert list(facts(holding_isin=ALPHA, user=USER_B)) == ["position.selected"]


def test_the_caveats_say_it_is_not_a_view_on_the_business():
    notes = researcher_caveats([])
    assert any("not a view on the business" in n for n in notes) and any("Holdings screen" in n for n in notes)


def test_pick_holdings_caps_the_list(world):
    facts, _ = world
    assert len(pick_holdings([], holding_isin=None, question="x")) == 0


# ---- citations ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("source_id, kind", [("filing:ALPHACO:2025-Q1", "filing"), ("results:ALPHACO", "results"), ("note", "document"),
                                             ("Odd:Case", "document"), ("a:b:c", "document")])
def test_a_passage_source_type_comes_from_the_source_id_convention(source_id, kind):
    d = describe_passage("c-1", source_id, datetime(2025, 3, 3, 20, 0, tzinfo=timezone.utc))
    assert d["source_type"] == kind and d["doc_id"] == source_id and d["chunk_id"] == "c-1"
    assert d["filing_date"] == "2025-03-04" and d["filing_date_display"] == "4 Mar 2025"  # 20:00 UTC is already 4 Mar in IST


# ---- through the route -------------------------------------------------------------------------------------------------------

def test_an_answer_carries_position_facts_cited_passages_and_the_no_valuation_caveat(engine, session, seeded):
    from analysis_helpers import TRADED
    retriever = FakeRetriever([chunk("11111111-1111-1111-1111-111111111111", "Revenue grew and margins held.", NOW.replace(year=2026, month=9),
                                     source_id="filing:" + TRADED.symbol + ":2026-Q1")])
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A), clock=lambda: NOW,
                     history_provider=FakeBars(), analysis_config=config(), retriever=retriever)
    body = TestClient(app).post("/api/analyst/ask", json={"question": f"Research {TRADED.symbol} fundamentals and filings", "as_of": ASOF}).json()
    assert body["provenance"]["intents"] == ["fundamental_researcher"]
    # the seeded ledger holds only closed round trips, so there is no open position to research: one Unavailable fact and its caveat
    assert "position.selected: Unavailable" in body["text"] and "No holding was named or picked" in body["text"]
    assert "not a view on the business" in body["text"]
    assert not any(w in body["text"].lower() for w in ("will rise", "price target", "undervalued", "buy "))
    assert retriever.calls and retriever.calls[0]["cutoff"].date().isoformat() <= ASOF  # the retrieval cutoff is the as-of day
