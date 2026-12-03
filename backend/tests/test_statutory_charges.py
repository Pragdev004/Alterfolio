"""Feature 017 step 2: pure statutory charge calculation and the strict rates loader."""

from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.domain.enums import Exchange, TradeSide
from app.domain.statutory_charges import ChargeRates, compute_charges, pick_period
from app.services.charges_config import load_charges_config

BUY, SELL = TradeSide.BUY, TradeSide.SELL
RATES = ChargeRates(effective_from=date(2020, 7, 1), stt_buy_pct=D("0.1"), stt_sell_pct=D("0.1"), stamp_buy_pct=D("0.015"),
                    sebi_pct=D("0.0001"), gst_pct=D("18"), brokerage_pct=D("0"),
                    exchange_txn_pct=((Exchange.NSE, D("0.00297")), (Exchange.BSE, D("0.00375"))), dp_sell_per_isin_day=D("0"))


def test_buy_has_stt_stamp_exchange_sebi_and_gst_on_the_right_bases():
    c = compute_charges(BUY, Exchange.NSE, D(100), D(1000), RATES)  # turnover 100,000
    assert c.stt == D("100") and c.stamp_duty == D("15")
    assert c.exchange_txn == D("2.97") and c.sebi == D("0.1") and c.brokerage == D(0) and c.dp == D(0)
    assert c.gst == (D("2.97") + D("0.1")) * D("0.18")  # GST on exchange + SEBI (+ brokerage), not on STT or stamp
    assert c.total == c.taxes_and_levies


def test_sell_has_no_stamp_duty_and_dp_only_when_it_applies():
    sell = compute_charges(SELL, Exchange.NSE, D(100), D(1000), RATES)
    assert sell.stamp_duty == D(0) and sell.stt == D("100") and sell.dp == D(0)
    paid = ChargeRates(**{**RATES.__dict__, "dp_sell_per_isin_day": D("15.34")})
    assert compute_charges(SELL, Exchange.NSE, D(1), D(10), paid, dp_applies=True).dp == D("15.34")
    assert compute_charges(SELL, Exchange.NSE, D(1), D(10), paid, dp_applies=False).dp == D(0)
    assert compute_charges(BUY, Exchange.NSE, D(1), D(10), paid, dp_applies=True).dp == D(0)  # DP is a sell-side charge


def test_bse_uses_its_own_exchange_rate_and_a_missing_rate_is_none_not_a_guess():
    assert compute_charges(BUY, Exchange.BSE, D(100), D(1000), RATES).exchange_txn == D("3.75")
    no_bse = ChargeRates(**{**RATES.__dict__, "exchange_txn_pct": ((Exchange.NSE, D("0.00297")),)})
    assert compute_charges(BUY, Exchange.BSE, D(1), D(1), no_bse) is None


def test_brokerage_is_in_the_gst_base():
    with_brokerage = ChargeRates(**{**RATES.__dict__, "brokerage_pct": D("0.5")})
    c = compute_charges(BUY, Exchange.NSE, D(100), D(1000), with_brokerage)
    assert c.brokerage == D("500") and c.gst == (D("500") + D("2.97") + D("0.1")) * D("0.18")
    assert c.total == c.taxes_and_levies + c.brokerage


def test_period_selection_uses_the_latest_period_not_after_the_date():
    later = ChargeRates(**{**RATES.__dict__, "effective_from": date(2024, 1, 1), "stt_buy_pct": D("0.2")})
    periods = (later, RATES)
    assert pick_period(periods, date(2023, 12, 31)) is RATES and pick_period(periods, date(2024, 1, 1)) is later
    assert pick_period(periods, date(2020, 6, 30)) is None  # before every period: no rates


def test_rates_must_be_finite_non_negative_decimals():
    for bad in (D("-1"), D("NaN")):
        with pytest.raises(ValueError):
            ChargeRates(**{**RATES.__dict__, "stt_buy_pct": bad})
    with pytest.raises(ValueError):
        ChargeRates(**{**RATES.__dict__, "exchange_txn_pct": ((Exchange.NSE, D(1)), (Exchange.NSE, D(2)))})


def test_the_shipped_file_loads_with_the_owner_verified_rates():
    cfg = load_charges_config(Path(__file__).resolve().parents[1] / "config" / "statutory_charges.toml")
    assert cfg.verified_on == date(2026, 12, 3) and len(cfg.periods) == 1 and cfg.dp_included is True
    (p,) = cfg.periods
    assert p.dp_sell_per_isin_day == D("15.34") and p.exchange_rate(Exchange.NSE) == D("0.00307") and p.exchange_rate(Exchange.BSE) == D("0.00375")


def test_loader_is_strict(tmp_path):
    assert load_charges_config(tmp_path / "missing.toml") is None
    good = open(Path(__file__).resolve().parents[1] / "config" / "statutory_charges.toml", encoding="utf-8").read()
    p = tmp_path / "c.toml"
    p.write_text(good.replace('verified_on = "2026-12-03"', 'verified_on = "2026-12-01"'), encoding="utf-8")
    assert load_charges_config(p).verified_on == date(2026, 12, 1)
    for bad in (good.replace('stt_buy_pct = "0.1"', "stt_buy_pct = 0.1"), good.replace('gst_pct = "18"', 'gst_pct = "x"'),
                good + '\n[[period]]\neffective_from = "2020-07-01"\n', good.replace('brokerage_pct = "0"\n', "")):
        p.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError):
            load_charges_config(p)
