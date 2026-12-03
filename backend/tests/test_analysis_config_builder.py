"""Feature 020 step 3: the API builds its analysis config from the reference files instead of an empty one."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from analysis_helpers import TRADED, TRADED_ISIN, config, seed_round_trips
from conftest import USER_A, USER_B
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.main import create_app
from app.config import Settings
from app.domain.instrument import Instrument
from app.services.analysis_config_builder import ConfigProvider, ReferenceBundle, build_config, load_reference
from app.services.analysis_toml import ReviewedWindow
from app.services.reference_files import ReferenceDataError
from tests.test_analysis_api import ASOF, NOW, FakeBars

TODAY = date(2026, 12, 3)


def nifty_csv(count=50):
    rows = ["Company Name,Industry,Symbol,Series,ISIN Code"] + [f"Co{i},Financial Services,SYM{i},EQ,INE{i:03d}A01010" for i in range(count)]
    return "\n".join(rows) + "\n"


def write_reference(directory, count=50):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "ind_nifty50list_2026-12-01.csv").write_text(nifty_csv(count), encoding="utf-8")


def trade(symbol="RELIANCE", isin="INE002A01018", day=date(2026, 3, 2)):
    from app.domain.enums import Exchange
    return SimpleNamespace(symbol=symbol, exchange=Exchange.NSE, isin=isin, trade_timestamp=datetime(day.year, day.month, day.day, 5, tzinfo=timezone.utc))


def test_no_files_means_no_claims(tmp_path):
    bundle = load_reference(tmp_path / "cfg", tmp_path / "ref")
    cfg = build_config(bundle, [trade()], today=TODAY)
    assert cfg.nifty50 == () and cfg.nifty50_note == "" and cfg.universe == () and cfg.corporate_action_reviewed is None


def test_a_nifty_file_gives_a_flagged_snapshot_with_provenance(tmp_path):
    write_reference(tmp_path / "ref")
    cfg = build_config(load_reference(tmp_path / "cfg", tmp_path / "ref"), [trade()], today=TODAY)
    assert len(cfg.nifty50) == 50 and cfg.nifty50_note
    assert "snapshot" in cfg.nifty50_note.lower() or "survivorship" in cfg.nifty50_note.lower()
    assert cfg.reference_provenance and cfg.reference_provenance[0]["file_name"].startswith("ind_nifty50list_")
    first_day = date(2026, 3, 2)
    assert all(m.from_date < first_day for m in cfg.nifty50)  # applied from before the first trade, not from today


def test_a_partial_nifty_file_fails_loudly(tmp_path):
    write_reference(tmp_path / "ref", count=40)
    with pytest.raises(ReferenceDataError):
        build_config(load_reference(tmp_path / "cfg", tmp_path / "ref"), [trade()], today=TODAY)


def test_the_repository_reference_files_load():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    bundle = load_reference(root / "config", root / "no-such-reference-dir")
    assert bundle.universe is not None and bundle.sector_map is None


def test_the_review_window_must_cover_the_period_up_to_today(tmp_path):
    inst = Instrument("RELIANCE", trade().exchange)
    short = ReviewedWindow(inst, date(2025, 1, 1), date(2026, 6, 1), ())
    full = ReviewedWindow(inst, date(2025, 1, 1), date(2026, 12, 31), ())
    t = [trade()]
    assert inst not in build_config(ReferenceBundle(None, (short,), None), t, today=TODAY).corporate_action_reviewed
    assert inst in build_config(ReferenceBundle(None, (full,), None), t, today=TODAY).corporate_action_reviewed


def test_future_trades_do_not_change_the_window_start(tmp_path):
    write_reference(tmp_path / "ref")
    bundle = load_reference(tmp_path / "cfg", tmp_path / "ref")
    base = build_config(bundle, [trade()], today=TODAY)
    more = build_config(bundle, [trade(), trade(day=date(2026, 11, 1))], today=TODAY)
    assert base.nifty50[0].from_date == more.nifty50[0].from_date


def test_the_api_asks_the_provider_with_the_requesting_user_only(engine, session):
    seed_round_trips(session, USER_A, 14)
    calls = []

    def provider(sess, user_id, now):
        calls.append(user_id)
        return config()

    for user in (USER_A, USER_B):
        app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=user), clock=lambda: NOW,
                         history_provider=FakeBars(), analysis_config_provider=provider)
        assert TestClient(app).get("/api/analysis/trips", params={"as_of": ASOF}).status_code == 200
    assert calls == [USER_A, USER_B]


def test_an_injected_static_config_still_wins_when_no_provider_is_given(engine):
    app = create_app(session_factory=sessionmaker(engine, expire_on_commit=False), settings=Settings(user_id=USER_A), clock=lambda: NOW,
                     history_provider=FakeBars(), analysis_config=config())
    assert app.state.analysis_config_provider is None
    assert TestClient(app).get("/api/analysis/meta").status_code == 200


def test_the_provider_class_reads_only_the_users_trades(engine, session):
    seed_round_trips(session, USER_A, 3)
    seed_round_trips(session, USER_B, 5, first=date(2026, 1, 5))
    cfg = ConfigProvider(ReferenceBundle(None, (), None))(session, USER_A, NOW)
    assert cfg.corporate_action_reviewed is None  # no windows given; building used only A's listings without error
