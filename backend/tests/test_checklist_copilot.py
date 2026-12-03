"""Feature 021 step 4: the checklist reaches the Copilot as facts and notes; statuses are words; no advice or valuation gets through."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D

import pytest
from conftest import USER_A
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.analyst.llm import FakeLLM
from app.analyst.types import Draft
from app.api.display import display_value
from app.api.main import create_app
from app.config import Settings
from app.providers.fundamentals.port import ANNUAL, EXCHANGE, FinancialRecord
from app.services.benchmarks_config import BenchmarkConfig
from app.services.fundamentals_store import FundamentalsStore
from tests.analysis_helpers import TRADED_ISIN
from tests.test_analysis_api import ASOF, NOW, FakeBars, config, seeded  # noqa: F401
from tests.test_fundamentals import held  # noqa: F401  (an open position in TEST1 on the as-of day)

AT = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
LINES = {"net_profit": D("100"), "operating_cash_flow": D("120"), "depreciation": D("20"), "capex": D("40"), "total_debt": D("100"),
         "total_equity": D("500"), "current_assets": D("400"), "current_liabilities": D("200"), "ebit": D("150"), "interest_expense": D("10"),
         "revenue": D("1000"), "receivables": D("100"), "total_assets": D("1000"), "shares_outstanding": D("1000")}


def store_with_history(tmp_path, years=(2023, 2024, 2025, 2026), isin=TRADED_ISIN, symbol="TEST1"):
    store = FundamentalsStore(tmp_path)
    recs = []
    for y in years:
        end = date(y, 3, 31)
        recs.append(FinancialRecord(isin, symbol, end, ANNUAL, end + timedelta(days=60), EXCHANGE, "test", f"{symbol}:ANNUAL:{end.isoformat()}", dict(LINES)))
    store.write(isin, recs, fetched_at=AT)
    return store


def api(engine, store, llm=None, **kw):
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A), clock=lambda: NOW,
                     history_provider=FakeBars(), analysis_config=config(), fundamentals=store, analyst_llm=llm, **kw)
    app.state.ollama_probe = lambda url: None
    return TestClient(app)


def body(tool="fundamental_researcher", question="audit the fundamentals"):
    return {"question": question, "as_of": ASOF, "tool": tool, "holding_isin": TRADED_ISIN}


def facts_of(response):
    return {f["name"]: f["display"] for f in response.json()["facts"]}


# ---- the researcher ------------------------------------------------------------------------------------------------------------

def test_the_researcher_gets_a_status_fact_per_check_shown_as_a_word(engine, held, tmp_path):
    r = api(engine, store_with_history(tmp_path)).post("/api/copilot/preview", json=body())
    facts = facts_of(r)
    assert facts["checklist.TEST1.earnings_streak.status"] == "PASS"
    assert facts["checklist.TEST1.debt_to_equity.status"] == "PASS" and facts["checklist.TEST1.debt_to_equity.debt_to_equity"] == "0.20×"
    assert facts["checklist.TEST1.promoter_pledge.status"] == "Unavailable"
    assert facts["checklist.TEST1.owner_earnings.owner_earnings"].startswith("₹")
    assert sum(1 for n in facts if n.endswith(".status")) == 13


def test_a_status_value_is_stored_as_zero_or_one_but_displayed_as_a_word():
    assert display_value("x.status", "0", "CHECK") == "PASS" and display_value("x.status", "1", "CHECK") == "FLAG"
    assert display_value("x.status", "Unavailable", "CHECK") == "Unavailable"
    assert display_value("x.d", "1.5", "MULTIPLE") == "1.50×" and display_value("x.d", "548", "DAYS") == "548 days"


def test_the_answer_is_verified_and_carries_the_disclaimer_and_the_reasons(engine, held, tmp_path):
    r = api(engine, store_with_history(tmp_path)).post("/api/copilot/ask", json=body())
    assert r.status_code == 200
    out = r.json()
    text = out["text"]
    assert out["verified"] is True and "PASS" in text
    assert "review triggers" in text and "not a verdict" in text and "Promoter pledge" in text
    assert "not ingested" in text


def test_a_failing_check_is_flagged_with_its_reason_in_words(engine, held, tmp_path):
    store = FundamentalsStore(tmp_path)
    weak = dict(LINES, total_debt=D("5000"))
    recs = [FinancialRecord(TRADED_ISIN, "TEST1", date(y, 3, 31), ANNUAL, date(y, 3, 31) + timedelta(days=60), EXCHANGE, "t", f"TEST1:ANNUAL:{y}", dict(weak))
            for y in (2023, 2024, 2025, 2026)]
    store.write(TRADED_ISIN, recs, fetched_at=AT)
    out = api(engine, store).post("/api/copilot/ask", json=body()).json()
    assert "Debt to equity" not in out["text"] or "FLAG" in out["text"]
    prev = facts_of(api(engine, store).post("/api/copilot/preview", json=body()))
    assert prev["checklist.TEST1.debt_to_equity.status"] == "FLAG" and prev["checklist.TEST1.debt_to_equity.debt_to_equity"] == "10.00×"


def test_no_statements_means_every_check_is_unavailable_and_the_answer_says_none_are_ingested(engine, held, tmp_path):
    out = api(engine, FundamentalsStore(tmp_path)).post("/api/copilot/ask", json=body()).json()
    assert "No verified filings ingested for this ISIN yet" in out["text"]
    prev = facts_of(api(engine, FundamentalsStore(tmp_path)).post("/api/copilot/preview", json=body()))
    statuses = {n: v for n, v in prev.items() if n.startswith("checklist.") and n.endswith(".status")}
    # every check that needs statements is Unavailable; the position check needs only the ledger (this one never averaged down)
    assert all(v == "Unavailable" for n, v in statuses.items() if "position_cross_check" not in n) and len(statuses) == 13


def test_earnings_yield_stays_unavailable_without_a_verified_benchmark_and_works_with_one(engine, held, tmp_path):
    store = store_with_history(tmp_path)
    none = facts_of(api(engine, store).post("/api/copilot/preview", json=body()))
    assert none["checklist.TEST1.earnings_yield.status"] == "Unavailable"
    configured = BenchmarkConfig(D("0.005"), "owner-verified source", date(2026, 12, 1))
    some = facts_of(api(engine, store, benchmark=configured).post("/api/copilot/preview", json=body()))
    assert some["checklist.TEST1.earnings_yield.status"] in ("PASS", "FLAG") and "checklist.TEST1.earnings_yield.earnings_yield" in some


def test_a_statement_not_yet_public_cannot_change_the_checklist(engine, held, tmp_path):
    base = store_with_history(tmp_path / "a", years=(2023, 2024, 2025, 2026))
    ahead = FundamentalsStore(tmp_path / "b")
    recs = base.all_records(TRADED_ISIN) + [FinancialRecord(TRADED_ISIN, "TEST1", date(2026, 9, 30), ANNUAL, date(2027, 1, 1), EXCHANGE, "t", "TEST1:ANNUAL:future",
                                                            dict(LINES, net_profit=D("-999"), operating_cash_flow=D("-999"), total_debt=D("99999")))]
    ahead.write(TRADED_ISIN, recs, fetched_at=AT)  # public only after the as-of day
    a = facts_of(api(engine, base).post("/api/copilot/preview", json=body()))
    b = facts_of(api(engine, ahead).post("/api/copilot/preview", json=body()))
    assert a == b


# ---- the auditor ---------------------------------------------------------------------------------------------------------------

def test_the_auditor_gives_portfolio_wide_checklist_counts(engine, held, tmp_path):
    facts = facts_of(api(engine, store_with_history(tmp_path)).post("/api/copilot/preview", json=body("digital_auditor", "audit my portfolio")))
    assert facts["checklist.holdings_checked"] == "1" and facts["checklist.holdings_without_statements"] == "0"
    total = sum(int(facts[f"checklist.{k}_count"]) for k in ("pass", "flag", "unavailable"))
    assert total == 13
    empty = facts_of(api(engine, FundamentalsStore(tmp_path / "none")).post("/api/copilot/preview", json=body("digital_auditor", "audit my portfolio")))
    assert empty["checklist.holdings_checked"] == "0" and empty["checklist.holdings_without_statements"] == "1" and empty["checklist.pass_count"] == "0"


# ---- guards and the prompt pack --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("claim", [
    "It passes every Graham check so it is a good buy.",
    "With a wide margin of safety the intrinsic value is well above the price.",
    "The business will rise further, buy below the fair value.",
])
def test_advice_built_on_the_checklist_is_rejected_and_the_raw_facts_are_shown(engine, held, tmp_path, claim):
    llm = FakeLLM([Draft(claim)] * 4)
    out = api(engine, store_with_history(tmp_path), llm=llm).post("/api/copilot/ask", json=body()).json()
    assert out["verified"] is False and "checklist.TEST1" in out["text"]
    for banned in ("good buy", "intrinsic", "margin of safety", "fair value", "will rise"):
        assert banned not in out["text"].lower()


def test_the_prompt_pack_carries_the_checklist_and_fills_status_placeholders(engine, held, tmp_path):
    c = api(engine, store_with_history(tmp_path))
    pack = c.post("/api/copilot/pack", json=body()).json()
    assert "checklist.TEST1.earnings_streak.status = PASS" in pack["prompt"]
    ok = c.post("/api/copilot/pack/verify", json={"pack_id": pack["pack_id"], "answer_text": "Profit every year: {fact:checklist.TEST1.earnings_streak.status}."}).json()
    assert ok["verified"] is True and "PASS" in ok["text"]
    typed = c.post("/api/copilot/pack/verify", json={"pack_id": pack["pack_id"], "answer_text": "It passed 4 checks."}).json()
    assert typed["verified"] is False
    advice = c.post("/api/copilot/pack/verify", json={"pack_id": pack["pack_id"], "answer_text": "A bargain, buy below fair value."}).json()
    assert advice["verified"] is False


def test_nothing_personal_reaches_the_pack_prompt(engine, held, tmp_path):
    pack = api(engine, store_with_history(tmp_path)).post("/api/copilot/pack", json=body()).json()
    assert "XXXXX" not in pack["prompt"] and "PAN" not in pack["prompt"].split("RULES")[0]

