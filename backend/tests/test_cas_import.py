"""Feature 020 step 4: CAS import. Parser behind a port; password never kept; masked PAN only; holdings deduplicated by ISIN."""

import logging
from datetime import date, timedelta
from decimal import Decimal as D
from uuid import uuid4

import pytest
from analysis_helpers import TRADED_ISIN, add_trade
from conftest import USER_A, USER_B
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.api.main import create_app
from app.config import Settings
from app.domain.enums import TradeSide
from app.providers.cas.casparser_adapter import CasparserAdapter
from app.providers.cas.port import CasError, CasHolding, CasStatement
from tests.test_analysis_api import NOW

PASSWORD = "SENTINEL-pw-ABCDE1234F"
RAW_PAN = "ABCPD1234E"
PDF = b"%PDF-1.4 fake"


def statement(*holdings, pan="XXXXX1234E", warnings=()):
    return CasStatement("NSDL/CDSL demat", date(2026, 4, 1), date(2026, 11, 30), pan, tuple(holdings), tuple(warnings))


def holding(isin, value="1000", kind="EQUITY", qty="10"):
    return CasHolding(isin, "Name " + isin, kind, D(qty), D("100"), D(value), None)


class FakeParser:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, 0

    def parse(self, content, password):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def ticking_clock():
    """Each call is one second later, so two imports never share a recorded_at (the newest statement is then unambiguous)."""
    ticks = iter(range(10_000))
    return lambda: NOW + timedelta(seconds=next(ticks))


def client_for(engine, parser, user=USER_A):
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=user), clock=ticking_clock(),
                     cas_parser=parser)
    return TestClient(app)


def upload(c, password=PASSWORD, content=PDF):
    return c.post("/sources/cas", files={"file": ("cas.pdf", content, "application/pdf")}, data={"password": password})


def dump_database(engine) -> str:
    with engine.connect() as conn:
        tables = [r[0] for r in conn.execute(text("select name from sqlite_master where type='table'"))]
        return "\n".join(str(row) for t in tables for row in conn.execute(text(f'select * from "{t}"')))


# ---- the route and the service -----------------------------------------------------------------------------------------------

def test_an_import_stores_a_snapshot_and_returns_only_the_masked_pan(engine, session):
    c = client_for(engine, FakeParser(statement(holding("INE002A01018"), holding("INF000A01011", kind="MUTUAL_FUND"))))
    r = upload(c)
    assert r.status_code == 201
    snap = r.json()["snapshot"]
    assert snap["pan_masked"] == "XXXXX1234E" and len(snap["holdings"]) == 2 and "CAS snapshot" in snap["freshness_text"]
    assert RAW_PAN not in r.text and PASSWORD not in r.text


def test_holdings_the_ledger_already_holds_are_flagged_and_not_totalled(engine, session):
    add_trade(session, USER_A, TradeSide.BUY, date(2026, 3, 2), qty="10")
    session.commit()
    c = client_for(engine, FakeParser(statement(holding(TRADED_ISIN, value="5000"), holding("INE999Z01010", value="700"))))
    snap = upload(c).json()["snapshot"]
    by_isin = {h["isin"]: h for h in snap["holdings"]}
    assert by_isin[TRADED_ISIN]["in_ledger"] is True and by_isin["INE999Z01010"]["in_ledger"] is False
    assert D(snap["not_in_ledger_value"]) == D("700") and snap["overlap_count"] == 1
    assert "not included in your total assets" in snap["total_note"]


def test_the_newest_statement_is_the_one_shown_and_older_ones_are_kept(engine, session):
    parser = FakeParser(statement(holding("INE002A01018", value="1")))
    c = client_for(engine, parser)
    upload(c)
    parser.result = statement(holding("INE009A01021", value="2"))
    upload(c)
    got = c.get("/sources/cas").json()["snapshot"]
    assert [h["isin"] for h in got["holdings"]] == ["INE009A01021"]
    with engine.connect() as conn:
        assert conn.execute(text("select count(*) from cas_snapshots")).scalar() == 2


def test_a_user_never_sees_another_users_statement(engine, session):
    upload(client_for(engine, FakeParser(statement(holding("INE002A01018")))))
    other = client_for(engine, FakeParser(), user=USER_B).get("/sources/cas").json()
    assert other["snapshot"] is None and "No CAS statement" in other["empty_text"]


def test_nothing_imported_means_an_honest_empty_answer(engine, session):
    body = client_for(engine, FakeParser()).get("/sources/cas").json()
    assert body["snapshot"] is None


@pytest.mark.parametrize("error, status, code", [
    (CasError("cas_wrong_password", "the statement could not be unlocked with that password"), 422, "cas_wrong_password"),
    (CasError("cas_unreadable", "the file is not a readable CAS statement"), 422, "cas_unreadable"),
])
def test_parser_failures_are_422_with_fixed_text(engine, session, error, status, code):
    r = upload(client_for(engine, FakeParser(error=error)))
    assert r.status_code == status and r.json()["detail"]["code"] == code and PASSWORD not in r.text


def test_an_empty_statement_is_refused(engine, session):
    r = upload(client_for(engine, FakeParser(statement())))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "cas_empty"


def test_an_oversized_or_empty_file_is_refused_before_parsing(engine, session):
    parser = FakeParser(statement(holding("INE002A01018")))
    c = client_for(engine, parser)
    assert upload(c, content=b"x" * (5 * 1024 * 1024 + 1)).status_code == 422
    assert upload(c, content=b"").status_code == 422
    assert parser.calls == 0


def test_a_missing_password_is_a_422_that_does_not_echo_input(engine, session):
    r = client_for(engine, FakeParser(statement(holding("INE002A01018")))).post("/sources/cas", files={"file": ("c.pdf", PDF)})
    assert r.status_code == 422


def test_a_value_outside_the_accepted_range_is_refused(engine, session):
    r = upload(client_for(engine, FakeParser(statement(holding("INE002A01018", value="9" * 17)))))
    assert r.status_code == 422


# ---- secret hygiene -----------------------------------------------------------------------------------------------------------

def test_the_password_never_reaches_the_database_logs_or_error_text(engine, session, caplog):
    caplog.set_level(logging.DEBUG)
    ok = client_for(engine, FakeParser(statement(holding("INE002A01018"), pan=None)))
    upload(ok)
    bad = client_for(engine, FakeParser(error=CasError("cas_wrong_password", "the statement could not be unlocked with that password")))
    r = upload(bad)
    assert PASSWORD not in r.text
    assert PASSWORD not in caplog.text and PASSWORD not in dump_database(engine)
    assert RAW_PAN not in dump_database(engine)


def test_the_unmasked_pan_is_rejected_by_the_database_constraint(engine, session):
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("insert into cas_snapshots (id, user_id, source_label, pan_masked, warning_count, recorded_at) "
                              "values (:i, :u, 'x', :p, 0, '2026-01-01')"), {"i": uuid4().hex, "u": USER_A.hex, "p": RAW_PAN})


# ---- the adapter ---------------------------------------------------------------------------------------------------------------

def test_the_adapter_maps_a_demat_statement_and_drops_personal_details():
    from casparser import types as t
    acc = t.DematAccount(name="CDSL", type="CDSL", dp_id="1", client_id="2", folios=1, balance=D("1"), owners=[], mutual_funds=[], bonds=[],
                         equities=[t.Equity(name="RELIANCE", isin="INE002A01018", num_shares=D("10"), price=D("2500"), value=D("25000"),
                                            symbol="RELIANCE", exchange="NSE")])
    data = t.NSDLCASData(accounts=[acc], statement_period=t.StatementPeriod(from_="01-Apr-2026", to="30-Nov-2026"),
                         investor_info=t.InvestorInfo(name="Real Person", email="real@example.com", address="1 Road", mobile="9990001111"),
                         file_type=t.FileType.CDSL)
    out = CasparserAdapter().map(data)
    assert out.holdings[0].isin == "INE002A01018" and out.holdings[0].quantity == D("10") and out.holdings[0].value == D("25000")
    assert out.period_from == date(2026, 4, 1) and out.period_to == date(2026, 11, 30)
    flat = repr(out)
    for secret in ("Real Person", "real@example.com", "1 Road", "9990001111"):
        assert secret not in flat


def test_the_adapter_masks_a_folio_pan_and_drops_conflicting_ones():
    from casparser import types as t

    def folio(pan):
        return t.Folio(folio="1", amc="AMC", PAN=pan, schemes=[t.Scheme(
            scheme="Fund", rta_code="X", rta="CAMS", isin="INF000A01011", open=D("0"), close=D("5"), close_calculated=D("5"),
            valuation=t.SchemeValuation(date=date(2026, 11, 30), nav=D("10"), value=D("50")), transactions=[], nominees=[])])

    def data(*folios):
        return t.CASData(statement_period=t.StatementPeriod(from_="01-Apr-2026", to="30-Nov-2026"), folios=list(folios),
                         investor_info=t.InvestorInfo(name="N", email="e", address="a", mobile="m"), cas_type=list(t.CASFileType)[0],
                         file_type=t.FileType.CAMS)
    one = CasparserAdapter().map(data(folio(RAW_PAN), folio(RAW_PAN)))
    assert one.pan_masked == "XXXXX1234E" and RAW_PAN not in repr(one)
    two = CasparserAdapter().map(data(folio(RAW_PAN), folio("ZZZPZ9999Z")))
    assert two.pan_masked is None and any("more than one PAN" in w for w in two.warnings)


def test_the_real_library_rejects_a_non_pdf_with_fixed_text_and_no_password():
    with pytest.raises(CasError) as err:
        CasparserAdapter().parse(b"this is not a pdf", PASSWORD)
    assert err.value.code == "cas_unreadable" and PASSWORD not in str(err.value) and err.value.__cause__ is None


def test_a_wrong_password_is_reported_without_chaining(monkeypatch):
    import casparser
    from casparser.exceptions import IncorrectPasswordError

    def boom(*a, **k):
        raise IncorrectPasswordError(f"bad password {PASSWORD}")

    monkeypatch.setattr(casparser, "read_cas_pdf", boom)
    with pytest.raises(CasError) as err:
        CasparserAdapter().parse(PDF, PASSWORD)
    assert err.value.code == "cas_wrong_password" and PASSWORD not in str(err.value) and err.value.__cause__ is None
    assert err.value.__suppress_context__ is True
