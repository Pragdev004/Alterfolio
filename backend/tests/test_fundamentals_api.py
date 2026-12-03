"""Feature 021 step 5: GET /api/fundamentals/audit. Server-built strings, user-scoped, point-in-time, honest when nothing is ingested."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D

from analysis_helpers import walk_floats
from conftest import USER_A, USER_B
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.main import create_app
from app.config import Settings
from app.providers.fundamentals.port import ANNUAL, EXCHANGE, FinancialRecord
from app.services.fundamentals_store import FundamentalsStore
from tests.analysis_helpers import TRADED_ISIN
from tests.test_analysis_api import ASOF, NOW, FakeBars, config, seeded  # noqa: F401
from tests.test_checklist_copilot import AT, LINES, api, store_with_history
from tests.test_fundamentals import held  # noqa: F401


def get(c, **params):
    return c.get("/api/fundamentals/audit", params={"as_of": ASOF, **params})


def only(body):
    assert len(body["holdings"]) == 1
    return body["holdings"][0]


def test_the_checklist_is_grouped_labelled_and_formatted_on_the_server(engine, held, tmp_path):
    b = get(api(engine, store_with_history(tmp_path))).json()
    h = only(b)
    assert h["symbol"] == "TEST1" and h["isin"] == TRADED_ISIN and h["has_statements"] is True
    assert [g["id"] for g in h["groups"]] == ["GRAHAM", "BUFFETT", "GOVERNANCE", "POSITION"]
    checks = {c["id"]: c for g in h["groups"] for c in g["checks"]}
    assert len(checks) == 13 and checks["earnings_streak"]["label"] == "Profit every year" and checks["earnings_streak"]["status"] == "PASS"
    de = {m["name"]: m for m in checks["debt_to_equity"]["metrics"]}["debt_to_equity"]
    assert de["display"] == "0.20×" and de["value"] == "0.2" and de["label"] == "Debt to equity"
    assert checks["promoter_pledge"]["status"] == "UNAVAILABLE" and "not ingested" in checks["promoter_pledge"]["reason"]
    assert h["summary"]["text"].endswith("unavailable") and h["copilot_question"].startswith("Audit the fundamentals of TEST1")
    assert "review triggers" in b["disclaimer"] and "G-Sec" in b["benchmark_text"] and b["as_of_display"] == "30 Sep 2026"


def test_every_figure_is_a_string_never_a_float(engine, held, tmp_path):
    assert list(walk_floats(get(api(engine, store_with_history(tmp_path))).json())) == []


def test_citations_name_each_statement_with_its_filing_date_basis(engine, held, tmp_path):
    h = only(get(api(engine, store_with_history(tmp_path))).json())
    assert len(h["citations"]) == 4 and all(c["basis"] == "EXCHANGE" and "published by the exchange" in c["basis_text"] for c in h["citations"])
    assert h["citations"][-1]["period_end_display"] == "31 Mar 2026" and not h["notes"][:0]
    assumed = FundamentalsStore(tmp_path / "x")
    end = date(2026, 3, 31)
    assumed.write(TRADED_ISIN, [FinancialRecord(TRADED_ISIN, "TEST1", end, ANNUAL, end + timedelta(days=90), "ASSUMED_LAG", "t", "TEST1:A", dict(LINES))], fetched_at=AT)
    h2 = only(get(api(engine, assumed)).json())
    assert any("assumed" in n for n in h2["notes"])


def test_with_nothing_ingested_the_holding_says_so_and_checks_are_unavailable(engine, held, tmp_path):
    h = only(get(api(engine, FundamentalsStore(tmp_path))).json())
    assert h["has_statements"] is False and h["summary"]["text"] == "No verified filings ingested for this ISIN yet" and h["citations"] == []
    statuses = {c["id"]: c["status"] for g in h["groups"] for c in g["checks"]}
    assert all(v == "UNAVAILABLE" for k, v in statuses.items() if k != "position_cross_check")


def test_a_statement_filed_after_the_day_cannot_change_the_page(engine, held, tmp_path):
    base = store_with_history(tmp_path / "a")
    ahead = FundamentalsStore(tmp_path / "b")
    future = FinancialRecord(TRADED_ISIN, "TEST1", date(2026, 9, 30), ANNUAL, date(2027, 1, 1), EXCHANGE, "t", "TEST1:future",
                             dict(LINES, net_profit=D("-999"), total_debt=D("99999")))
    ahead.write(TRADED_ISIN, base.all_records(TRADED_ISIN) + [future], fetched_at=AT)
    assert get(api(engine, base)).json() == get(api(engine, ahead)).json()


def test_a_user_sees_only_their_own_holdings(engine, held, tmp_path):
    store = store_with_history(tmp_path)
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_B), clock=lambda: NOW,
                     history_provider=FakeBars(), analysis_config=config(), fundamentals=store)
    b = get(TestClient(app)).json()
    assert b["holdings"] == [] and "nothing to check" in b["empty_text"]


def test_the_default_day_is_today_in_india_and_a_bad_date_is_a_422(engine, held, tmp_path):
    c = api(engine, store_with_history(tmp_path))
    assert c.get("/api/fundamentals/audit").json()["as_of"] == "2026-12-01"  # the injected clock
    assert c.get("/api/fundamentals/audit", params={"as_of": "not-a-date"}).status_code == 422


def test_no_pan_or_account_detail_is_in_the_response(engine, held, tmp_path):
    assert "XXXXX" not in get(api(engine, store_with_history(tmp_path))).text
