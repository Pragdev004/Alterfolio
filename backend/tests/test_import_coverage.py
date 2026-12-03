"""Feature 016 step 5: coverage ranges, gaps, status fields, migration backfill, no hindsight, user isolation."""

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.services.import_coverage import DateRange, find_gaps, gap_text, gap_warning, merge_ranges
from tests.test_migration import alembic_config

D = date


def rng(a, b):
    return DateRange(a, b)


def test_overlapping_and_touching_ranges_merge_and_unrelated_ones_do_not():
    merged = merge_ranges([rng(D(2025, 1, 10), D(2025, 1, 20)), rng(D(2025, 1, 1), D(2025, 1, 12)),
                           rng(D(2025, 1, 21), D(2025, 1, 25)), rng(D(2025, 3, 1), D(2025, 3, 5))])
    assert merged == [rng(D(2025, 1, 1), D(2025, 1, 25)), rng(D(2025, 3, 1), D(2025, 3, 5))]


def test_a_range_inside_another_changes_nothing():
    assert merge_ranges([rng(D(2025, 1, 1), D(2025, 1, 30)), rng(D(2025, 1, 5), D(2025, 1, 6))]) == [rng(D(2025, 1, 1), D(2025, 1, 30))]


def test_gap_is_the_span_between_ranges_and_before_the_first_is_not_a_gap():
    merged = [rng(D(2025, 1, 1), D(2025, 1, 25)), rng(D(2025, 3, 1), D(2025, 3, 5))]
    (gap,) = find_gaps(merged)
    assert gap == rng(D(2025, 1, 26), D(2025, 2, 28))
    assert gap_text(gap) == "No uploaded tradebook has trades dated between 26 Jan 2025 and 28 Feb 2025."
    assert find_gaps(merged[:1]) == [] and find_gaps([]) == []


def test_gaps_ignore_dates_after_as_of():
    merged = [rng(D(2025, 1, 1), D(2025, 1, 25)), rng(D(2025, 3, 1), D(2025, 3, 5))]
    assert find_gaps(merged, as_of=D(2025, 1, 20)) == []  # the gap starts after the viewed day
    assert find_gaps(merged, as_of=D(2025, 2, 10)) == [rng(D(2025, 1, 26), D(2025, 2, 10))]  # cut at as_of
    assert find_gaps(merged, as_of=D(2025, 6, 1)) == [rng(D(2025, 1, 26), D(2025, 2, 28))]


def test_gap_warning_wording():
    one = [rng(D(2025, 1, 26), D(2025, 2, 28))]
    assert gap_warning([]) is None
    assert gap_warning(one).endswith("Figures that depend on those dates may be incomplete.")
    assert gap_warning(one + one).startswith("2 date ranges are not covered")


def test_a_range_cannot_end_before_it_starts():
    with pytest.raises(ValueError):
        DateRange(D(2025, 2, 1), D(2025, 1, 1))


# ---- through the import service and the route -------------------------------------------------------------------------

from tests.test_api_imports import csv_bytes, post_csv, r  # noqa: E402  (fixtures: client, app, session)
from tests.test_api_imports import app, as_user, client  # noqa: E402,F401  (fixtures)
from tests.conftest import USER_B  # noqa: E402


def day(n, **kw):
    return r(n, ts=f"2025-{kw.pop('month', 1):02d}-{kw.pop('d', 5):02d}T09:30:00", **kw)


def test_the_batch_records_first_and_last_ist_trade_date_including_duplicates(client, session):
    post_csv(client, csv_bytes(day(1, d=5), day(2, d=9)), name="a.csv")
    post_csv(client, csv_bytes(day(1, d=5)), name="dup.csv")  # an all-duplicate file still proves coverage
    out = client.get("/imports/status").json()
    assert out["coverage"] == [{"from_date": "2025-01-05", "to_date": "2025-01-09", "from_display": "5 Jan 2025",
                                "to_display": "9 Jan 2025", "text": None}]
    assert out["gaps"] == [] and out["gap_text"] is None


def test_two_uploads_with_a_hole_between_them_report_a_gap_then_a_third_closes_it(client):
    post_csv(client, csv_bytes(day(1, d=5), day(2, d=9)), name="jan.csv")
    post_csv(client, csv_bytes(day(3, month=3, d=3), day(4, month=3, d=7)), name="mar.csv")
    out = client.get("/imports/status").json()
    assert [g["text"] for g in out["gaps"]] == ["No uploaded tradebook has trades dated between 10 Jan 2025 and 2 Mar 2025."]
    assert out["gap_text"].endswith("may be incomplete.") and len(out["coverage"]) == 2
    post_csv(client, csv_bytes(day(5, month=1, d=10), day(6, month=3, d=2)), name="between.csv")
    out = client.get("/imports/status").json()
    assert out["gaps"] == [] and len(out["coverage"]) == 1


def test_status_gaps_respect_the_as_of_query(client):
    post_csv(client, csv_bytes(day(1, d=5)), name="jan.csv")
    post_csv(client, csv_bytes(day(2, month=3, d=3)), name="mar.csv")
    assert client.get("/imports/status", params={"as_of": "2025-01-20"}).json()["gaps"][0]["to_date"] == "2025-01-20"
    assert client.get("/imports/status", params={"as_of": "2025-01-05"}).json()["gaps"] == []


def test_coverage_is_per_user(client, app):
    post_csv(client, csv_bytes(day(1, d=5)), name="a.csv")
    as_user(app, USER_B)
    assert client.get("/imports/status").json()["coverage"] == []


def test_a_file_with_no_valid_rows_has_no_coverage(client):
    post_csv(client, csv_bytes(r(1, side="hold")), name="bad.csv")
    assert client.get("/imports/status").json()["coverage"] == []


# ---- migration -------------------------------------------------------------------------------------------------------------

def test_0004_backfills_existing_batches_from_their_trades_in_ist():
    engine = create_engine("sqlite+pysqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    cfg = alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0003")
        uid, with_rows, empty = "0" * 31 + "a", uuid4().hex, uuid4().hex
        conn.execute(text("INSERT INTO users (id, created_at) VALUES (:u, '2026-01-01 00:00:00.000000')"), {"u": uid})
        for bid in (with_rows, empty):
            conn.execute(text("INSERT INTO import_batches (id, user_id, file_name, file_sha256, total_rows, imported, duplicates,"
                              " rejected_total, created_at) VALUES (:i, :u, 'f', 'x', 0, 0, 0, 0, '2026-01-01 00:00:00.000000')"),
                         {"i": bid, "u": uid})
        for n, ts in enumerate(("2025-01-05 20:00:00.000000", "2025-01-09 03:00:00.000000")):  # 20:00 UTC is already 6 Jan in IST
            conn.execute(text(
                "INSERT INTO trades (id, user_id, symbol, name, asset_type, exchange, currency, side, quantity, price_per_unit,"
                " brokerage_fee, taxes, trade_timestamp, recorded_at, broker, broker_trade_id, source, status, isin,"
                " charges_provided, import_batch_id) VALUES (:id, :u, 'S', NULL, NULL, 'NSE', 'INR', 'BUY', '1', '1', '0', '0',"
                " :ts, '2026-01-01 00:00:00.000000', 'ZERODHA', :b, 'IMPORT', 'EXECUTED', 'ZZ0AAAA00001', 0, :bid)"),
                {"id": uuid4().hex, "u": uid, "ts": ts, "b": str(n), "bid": with_rows})
        command.upgrade(cfg, "0004")
        rows = dict(conn.execute(text("SELECT id, covered_from || '|' || covered_to FROM import_batches")).all())
        assert rows[with_rows] == "2025-01-06|2025-01-09" and rows[empty] is None
        command.downgrade(cfg, "0003")
        assert "covered_from" not in {c["name"] for c in __import__("sqlalchemy").inspect(conn).get_columns("import_batches")}
