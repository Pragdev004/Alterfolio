"""Feature 016 step 7: whatever order or split the files arrive in, the stored ledger and everything folded from it agree."""

import itertools
import random
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.domain.enums import Exchange, TradeSide
from app.domain.instrument import Instrument
from app.repositories.trade_repository import TradeRepository
from app.repositories.user_repository import UserRepository
from app.services.holdings import LedgerEntry, fold_ledger
from app.services.tradebook_import import TradebookImportService, _entry
from tests.conftest import USER_A, make_engine
from tests.test_tradebook_import import ALPHA, BETA, csv_bytes, r

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
SYMBOL = {ALPHA: "ALPHACO", BETA: "BETACO"}


def world(seed):
    """Random trades over two ISINs and both exchanges, on a few shared instants so ties occur."""
    rng = random.Random(seed)
    instants = [f"2020-03-0{d}T09:{m}:00" for d in (2, 3, 4) for m in (30, 31)]
    rows = []
    for tid in range(1, 15):
        isin = rng.choice((ALPHA, BETA))
        rows.append(r(tid, side=rng.choice(("buy", "buy", "sell")), qty=str(rng.randint(1, 9)), price=str(rng.randint(90, 110)),
                      isin=isin, symbol=SYMBOL[isin], exchange=rng.choice(("NSE", "BSE")), ts=rng.choice(instants)))
    return rows


def split(rows, parts, rng, overlap=True):
    files = [[] for _ in range(parts)]
    for row in rows:
        files[rng.randrange(parts)].append(row)
        if overlap and rng.random() < 0.2:  # the same row in a second file: a duplicate across files
            files[rng.randrange(parts)].append(row)
    return [f for f in files if f]


def replay(files):
    ticks, ids = itertools.count(), itertools.count(1)
    with Session(make_engine()) as session:
        UserRepository(session).ensure(USER_A)
        session.commit()
        svc = TradebookImportService.for_session(session, clock=lambda: NOW + timedelta(seconds=next(ticks)),
                                                 id_factory=lambda: UUID(int=next(ids) + 0x1000))
        results = [svc.import_tradebook(user_id=USER_A, file_name="f.csv", content=csv_bytes(*f)) for f in files]
        effective = TradeRepository(session).list_effective(user_id=USER_A)
        content = sorted((t.isin, t.exchange.value, t.side.value, t.quantity, t.price_per_unit, t.trade_timestamp, t.broker_trade_id)
                         for t in effective)
        folded = fold_ledger([_entry(t) for t in effective], strict=False)
        holdings = sorted((h.key.isin, h.quantity, h.invested_amount) for h in folded.holdings)
        realized = sorted((x.key.isin, x.net_sale_proceeds, x.cost_of_sold, x.realized_pnl, x.unmatched_quantity) for x in folded.realized)
        return content, holdings, realized, results


@pytest.mark.parametrize("seed", range(6))
def test_every_upload_order_of_every_split_gives_the_same_ledger(seed):
    rows = world(seed)
    rng = random.Random(1000 + seed)
    reference = replay([rows])[:3]  # the merged single upload
    for parts in (2, 3):
        files = split(rows, parts, rng)
        for perm in itertools.permutations(files):
            got = replay(list(perm))
            assert got[:3] == reference, (seed, parts)
            assert all(res.rejected_total == 0 for res in got[3])  # nothing is rejected for ordering


def test_owner_repro_newest_file_first():
    buys = [r(1, qty="10", exchange="NSE", ts="2020-03-02T09:30:00"), r(2, qty="10", exchange="BSE", ts="2020-03-02T09:31:00")]
    sells = [r(3, side="sell", qty="20", exchange="BSE", ts="2020-03-03T09:30:00")]
    for files in ([sells, buys], [buys, sells]):
        content, holdings, realized, results = replay(files)
        assert holdings == [] and results[-1].unmatched_sells == 0 and results[-1].rejected_total == 0
        assert realized[0][4] == D(0) and realized[0][3] == D(0)  # no unmatched quantity; 20 sold at the cost it was bought


def test_resolution_equals_the_merged_upload():
    older = [r(1, qty="10", ts="2020-03-02T09:30:00")]
    newer = [r(2, side="sell", qty="10", ts="2020-03-05T09:30:00")]
    first = replay([newer])
    assert first[2][0][4] == D(10) and first[3][0].unmatched_sells == 1  # unmatched until the older file arrives
    assert replay([newer, older])[:3] == replay([older + newer])[:3]


def test_reuploading_a_file_changes_nothing():
    files = [world(1)]
    once, twice = replay(files), replay(files + files)
    assert once[:3] == twice[:3]
    assert twice[3][1].imported == 0 and twice[3][1].duplicates == twice[3][0].imported


# ---- performance guards (spec 11) ------------------------------------------------------------------------------------

def _entries(n):
    rng = random.Random(7)
    base = datetime(2020, 1, 1, tzinfo=timezone.utc)
    out = []
    for i in range(n):
        isin = f"ZZ0ISIN{rng.randrange(40):05d}"[:12]
        out.append(LedgerEntry(
            id=uuid4(), instrument=Instrument("S" + isin[-2:], rng.choice((Exchange.NSE, Exchange.BSE))),
            side=rng.choice((TradeSide.BUY, TradeSide.BUY, TradeSide.SELL)), quantity=D(rng.randint(1, 50)), price_per_unit=D(rng.randint(50, 500)),
            brokerage_fee=D(0), taxes=D(0), trade_timestamp=base + timedelta(minutes=i), recorded_at=base, isin=isin,
            broker_trade_id=str(i), charges_provided=False))
    return out


def test_fold_of_10000_trades_stays_within_the_budget():
    entries = _entries(10_000)
    started = time.perf_counter()
    fold_ledger(entries, strict=False)
    elapsed = time.perf_counter() - started
    assert elapsed < 0.5, f"fold took {elapsed:.3f}s"  # spec budget is 100 ms on the owner's machine; 0.5 s guards CI noise


def test_import_of_5000_rows_never_replays_history_per_row(monkeypatch):
    from app.services import holdings
    calls = []
    real = holdings._fold
    monkeypatch.setattr(holdings, "_fold", lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    rows = [r(i, qty="1", price="100", ts=f"2020-03-02T09:{i % 60:02d}:00") for i in range(1, 5001)]
    started = time.perf_counter()
    result = replay([rows])[3][0]
    assert result.imported == 5000 and result.rejected_total == 0
    assert len(calls) <= 2  # one fold for the count in the service, one in this test's read; never one per row
    assert time.perf_counter() - started < 60
