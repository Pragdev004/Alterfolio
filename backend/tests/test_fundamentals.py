"""Feature 020 step 5: statement records, point-in-time store, adapter mapping, researcher facts, honest absence. No network."""

import importlib.util
import json
from pathlib import Path
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal as D

import pytest
from conftest import USER_A
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.copilot_tools import fundamental_researcher_tool
from app.api.main import create_app
from app.config import Settings
from app.domain.timezones import IST
from app.providers.fundamentals.port import (ANNUAL, ASSUMED_LAG, EXCHANGE, LAG_DAYS, QUARTERLY, FinancialRecord, FundamentalsError,
                                             assumed_filing_date)
from app.services.fundamentals_store import NONE_INGESTED, FundamentalsStore, FundamentalsStoreError, apply_exchange_dates, passage_text
from app.services.ledger import LedgerService
from tests.analysis_helpers import TRADED_ISIN
from tests.test_analysis_api import ASOF, NOW, FakeBars, config, seeded  # noqa: F401
from tests.test_copilot_researcher import world  # noqa: F401  (a ledger with ALPHACO and BETACO)
from tests.test_tradebook_import import ALPHA

AT = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)

_spec = importlib.util.spec_from_file_location("fetch_fundamentals", Path(__file__).resolve().parents[1] / "scripts" / "fetch_fundamentals.py")
fetch_fundamentals = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch_fundamentals)
to_chunk_inputs = fetch_fundamentals.to_chunk_inputs


def record(period_end=date(2025, 3, 31), kind=ANNUAL, filing=None, basis=ASSUMED_LAG, isin=ALPHA, symbol="ALPHACO", **metrics):
    metrics = metrics or {"revenue": D("1000"), "net_profit": D("100"), "operating_cash_flow": D("120"), "capex": D("30"),
                          "total_debt": D("200"), "total_equity": D("800")}
    return FinancialRecord(isin, symbol, period_end, kind, filing or assumed_filing_date(period_end, kind), basis, "test",
                           f"{symbol}:{kind}:{period_end.isoformat()}", metrics)


# ---- records and the lag -------------------------------------------------------------------------------------------------------

def test_the_assumed_lag_is_conservative_and_per_kind():
    assert assumed_filing_date(date(2025, 3, 31), ANNUAL) == date(2025, 3, 31) + timedelta(days=90)
    assert assumed_filing_date(date(2025, 6, 30), QUARTERLY) == date(2025, 6, 30) + timedelta(days=60)
    assert LAG_DAYS[ANNUAL] >= 60 and LAG_DAYS[QUARTERLY] >= 45  # never shorter than the legal deadlines


@pytest.mark.parametrize("change", [
    {"period_kind": "WEEKLY"}, {"filing_date_basis": "GUESS"}, {"filing_date": date(2025, 1, 1)},
])
def test_a_record_rejects_bad_fields(change):
    base = dict(isin=ALPHA, symbol="A", period_end=date(2025, 3, 31), period_kind=ANNUAL, filing_date=date(2025, 6, 29),
                filing_date_basis=ASSUMED_LAG, source="t", doc_id="d", metrics={"revenue": D("1")})
    with pytest.raises(ValueError):
        FinancialRecord(**{**base, **change})


def test_a_record_rejects_unknown_or_non_decimal_metrics():
    for metrics in ({"mystery": D("1")}, {"revenue": 1.5}, {"revenue": D("NaN")}):
        with pytest.raises(ValueError):
            record(**metrics)


# ---- the store: point in time --------------------------------------------------------------------------------------------------

def test_a_record_is_invisible_until_its_filing_date(tmp_path):
    store = FundamentalsStore(tmp_path)
    r = record()  # period ended 31 Mar 2025, assumed public 29 Jun 2025
    store.write(ALPHA, [r], fetched_at=AT)
    assert store.records_as_of(ALPHA, date(2025, 6, 28)) == []  # the period had ended, the filing had not happened
    assert [x.doc_id for x in store.records_as_of(ALPHA, date(2025, 6, 29))] == [r.doc_id]  # inclusive on the day


def test_the_store_round_trips_exact_decimals_and_basis(tmp_path):
    store = FundamentalsStore(tmp_path)
    r = record(basis=EXCHANGE, filing=date(2025, 5, 1))
    store.write(ALPHA, [r], fetched_at=AT)
    back = store.all_records(ALPHA)[0]
    assert back == r and back.filing_date_basis == EXCHANGE and isinstance(back.metrics["revenue"], D)


def test_no_file_means_no_records_never_a_guess(tmp_path):
    assert FundamentalsStore(tmp_path).records_as_of(ALPHA, date(2030, 1, 1)) == []


def test_the_store_refuses_path_tricks_and_foreign_records_and_naive_times(tmp_path):
    store = FundamentalsStore(tmp_path)
    for bad in ("../etc/passwd", "short", "INE000A010!0"):
        with pytest.raises(ValueError):
            store.all_records(bad)
    with pytest.raises(ValueError):
        store.write(ALPHA, [record(isin="INE999Z01010")], fetched_at=AT)
    with pytest.raises(ValueError):
        store.write(ALPHA, [record()], fetched_at=datetime(2026, 1, 1))


def test_a_malformed_file_fails_loudly(tmp_path):
    (tmp_path / f"{ALPHA}.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(FundamentalsStoreError):
        FundamentalsStore(tmp_path).all_records(ALPHA)
    (tmp_path / f"{ALPHA}.json").write_text(json.dumps({"records": [{"isin": ALPHA}]}), encoding="utf-8")
    with pytest.raises(FundamentalsStoreError):
        FundamentalsStore(tmp_path).all_records(ALPHA)


# ---- exchange dates ------------------------------------------------------------------------------------------------------------

def test_an_exchange_filing_replaces_the_assumed_date_and_the_earliest_wins():
    r = record()
    out = apply_exchange_dates([r], [{"period_end": date(2025, 3, 31), "broadcast_date": date(2025, 5, 20)},
                                     {"period_end": date(2025, 3, 31), "broadcast_date": date(2025, 5, 2)}])[0]
    assert out.filing_date == date(2025, 5, 2) and out.filing_date_basis == EXCHANGE and out.metrics == r.metrics


def test_an_exchange_date_before_the_period_end_is_ignored_as_bad_data():
    r = record()
    assert apply_exchange_dates([r], [{"period_end": date(2025, 3, 31), "broadcast_date": date(2025, 1, 1)}])[0] == r


def test_a_period_without_an_exchange_filing_stays_assumed():
    assert apply_exchange_dates([record()], [{"period_end": date(2024, 3, 31), "broadcast_date": date(2024, 5, 1)}])[0].filing_date_basis == ASSUMED_LAG


# ---- passages for the retrieval index -----------------------------------------------------------------------------------------

def test_passages_are_dated_at_the_start_of_the_filing_day_in_ist_and_say_how_the_date_was_known():
    r = record()
    chunk = to_chunk_inputs([r])[0]
    assert chunk.published_at == datetime.combine(r.filing_date, time.min, tzinfo=IST)
    cutoff_day_before = datetime.combine(r.filing_date - timedelta(days=1), time.max, tzinfo=IST)
    cutoff_same_day = datetime.combine(r.filing_date, time.max, tzinfo=IST)
    assert chunk.published_at > cutoff_day_before and chunk.published_at <= cutoff_same_day
    assert "assumed" in chunk.text and chunk.source_id.startswith("statement:" + ALPHA)
    assert to_chunk_inputs([r]) == to_chunk_inputs([r])  # deterministic
    assert "published by the exchange" in passage_text(record(basis=EXCHANGE, filing=date(2025, 5, 1)))


# ---- the adapter -----------------------------------------------------------------------------------------------------------------

def frames():
    pd = pytest.importorskip("pandas")
    cols = [pd.Timestamp("2025-03-31"), pd.Timestamp("2024-03-31")]
    nan = float("nan")
    return {
        "income": pd.DataFrame({cols[0]: [1000.4, 100.5, 50.0], cols[1]: [900.0, nan, 40.0]}, index=["Total Revenue", "Net Income", "EBIT"]),
        "cashflow": pd.DataFrame({cols[0]: [120.0, -30.0], cols[1]: [110.0, -25.0]}, index=["Operating Cash Flow", "Capital Expenditure"]),
        "balance": pd.DataFrame({cols[0]: [200.0], cols[1]: [180.0]}, index=["Total Debt"]),
    }


def test_the_adapter_maps_lines_rounds_half_even_and_marks_capex_as_an_outflow():
    from app.providers.fundamentals.yfinance_adapter import build_records
    recs = {r.period_end: r for r in build_records("ALPHACO", ALPHA, frames(), ANNUAL)}
    latest = recs[date(2025, 3, 31)]
    assert latest.metrics["revenue"] == D("1000") and latest.metrics["net_profit"] == D("100")  # 100.5 -> 100 (half-even)
    assert latest.metrics["capex"] == D("30") and latest.metrics["operating_cash_flow"] == D("120")
    assert latest.filing_date_basis == ASSUMED_LAG and latest.filing_date == date(2025, 3, 31) + timedelta(days=90)
    assert latest.doc_id == "ALPHACO:ANNUAL:2025-03-31"


def test_a_missing_line_is_absent_never_zero():
    from app.providers.fundamentals.yfinance_adapter import build_records
    older = {r.period_end: r for r in build_records("ALPHACO", ALPHA, frames(), ANNUAL)}[date(2024, 3, 31)]
    assert "net_profit" not in older.metrics and "revenue" in older.metrics


def test_to_rupees_handles_junk_without_float_calls():
    from app.providers.fundamentals.yfinance_adapter import to_rupees
    assert to_rupees(float("nan")) is None and to_rupees(None) is None and to_rupees(True) is None and to_rupees("x") is None
    assert to_rupees(2.5) == D("2") and to_rupees(3.5) == D("4")


def test_a_source_failure_is_fixed_text_without_the_cause(monkeypatch):
    pytest.importorskip("yfinance")
    import yfinance
    from app.providers.fundamentals.yfinance_adapter import YFinanceSource

    class Boom:
        def __init__(self, *a): raise RuntimeError("secret response body")

    monkeypatch.setattr(yfinance, "Ticker", Boom)
    with pytest.raises(FundamentalsError) as err:
        YFinanceSource().fetch("ALPHACO", ALPHA)
    assert "secret" not in str(err.value) and err.value.__cause__ is None


# ---- the researcher tool ---------------------------------------------------------------------------------------------------------

AS_OF = date(2025, 7, 1)


def researcher(session, clock, id_factory, store):
    ledger = LedgerService.for_session(session, clock=clock, id_factory=id_factory)
    return fundamental_researcher_tool(ledger=ledger, question=None, holding_isin=ALPHA, fundamentals=store)


def test_statement_facts_cite_their_document_and_use_the_latest_public_annual_record(world, session, clock, id_factory, tmp_path):  # noqa: F811
    store = FundamentalsStore(tmp_path)
    store.write(ALPHA, [record(date(2024, 3, 31)), record(date(2025, 3, 31), net_profit=D("150"), revenue=D("2000"))], fetched_at=AT)
    tool = researcher(session, clock, id_factory, store)
    got = {f.name: f for f in tool(USER_A, date(2025, 7, 1))}
    assert got["fundamentals.ALPHACO.revenue"].value == "2000" and got["fundamentals.ALPHACO.net_profit"].value == "150"
    assert got["fundamentals.ALPHACO.revenue"].source == "statement:ALPHACO:ANNUAL:2025-03-31"
    assert got["fundamentals.ALPHACO.capex"].value == "Unavailable"  # a line the record lacks is Unavailable, not zero
    assert any("assumed date" in n for n in tool.notes(USER_A, date(2025, 7, 1)))


def test_before_the_filing_date_the_newer_statement_cannot_be_used(world, session, clock, id_factory, tmp_path):  # noqa: F811
    store = FundamentalsStore(tmp_path)
    store.write(ALPHA, [record(date(2024, 3, 31)), record(date(2025, 3, 31), revenue=D("2000"))], fetched_at=AT)
    got = {f.name: f for f in researcher(session, clock, id_factory, store)(USER_A, date(2025, 6, 1))}  # FY25 not yet public
    assert got["fundamentals.ALPHACO.revenue"].value == "1000"  # falls back to FY24, never peeks at FY25


def test_with_nothing_public_yet_the_tool_says_so_in_words(world, session, clock, id_factory, tmp_path):  # noqa: F811
    store = FundamentalsStore(tmp_path)
    tool = researcher(session, clock, id_factory, store)
    got = {f.name: f for f in tool(USER_A, AS_OF)}
    assert got["fundamentals.ALPHACO.statements"].value == "Unavailable"
    assert any(NONE_INGESTED in n for n in tool.notes(USER_A, AS_OF))
    assert any("Promoter pledge" in n for n in tool.notes(USER_A, AS_OF))


def test_exchange_dated_records_are_described_as_published(world, session, clock, id_factory, tmp_path):  # noqa: F811
    store = FundamentalsStore(tmp_path)
    store.write(ALPHA, [record(basis=EXCHANGE, filing=date(2025, 5, 1))], fetched_at=AT)
    tool = researcher(session, clock, id_factory, store)
    notes = " ".join(tool.notes(USER_A, AS_OF))
    assert "published by the exchange" in notes and "assumed" not in notes


# ---- end to end through the API ---------------------------------------------------------------------------------------------------

@pytest.fixture
def held(seeded):  # noqa: F811
    """The seeded round trips are all closed; add an open position so the researcher has a holding on the as-of day."""
    from tests.analysis_helpers import add_trade
    from app.domain.enums import TradeSide
    add_trade(seeded, USER_A, TradeSide.BUY, date(2026, 9, 1), qty="5")
    seeded.commit()
    return seeded


def api(engine, store):
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A), clock=lambda: NOW,
                     history_provider=FakeBars(), analysis_config=config(), fundamentals=store)
    app.state.ollama_probe = lambda url: None
    return TestClient(app)


def test_the_api_answer_names_the_missing_filings(engine, held, tmp_path):
    r = api(engine, FundamentalsStore(tmp_path)).post("/api/copilot/ask", json={
        "question": "check the business", "as_of": ASOF, "tool": "fundamental_researcher", "holding_isin": TRADED_ISIN})
    assert r.status_code == 200 and NONE_INGESTED in r.json()["text"]


def test_the_api_answer_carries_the_statement_facts_and_the_basis_note(engine, held, tmp_path):
    store = FundamentalsStore(tmp_path)
    store.write(TRADED_ISIN, [record(date(2025, 3, 31), isin=TRADED_ISIN, symbol="TEST1")], fetched_at=AT)
    body = api(engine, store).post("/api/copilot/preview", json={
        "question": "check the business", "as_of": ASOF, "tool": "fundamental_researcher", "holding_isin": TRADED_ISIN}).json()
    names = {f["name"] for f in body["facts"]}
    assert "fundamentals.TEST1.revenue" in names and "fundamentals.TEST1.net_profit" in names
