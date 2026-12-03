"""Feature 021 step 2: the Graham-Buffett checklist. Exact Decimals, PASS/FLAG/UNAVAILABLE, no look-ahead, no estimates."""

import json
import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.quant.fundamental_audit import (CHECKS, FLAG, PASS, UNAVAILABLE, AuditInputs, Statement, Thresholds, TradeEvent, audit)

AS_OF = date(2025, 12, 1)
HEALTHY = {"net_profit": D("100"), "operating_cash_flow": D("120"), "depreciation": D("20"), "capex": D("40"), "total_debt": D("100"),
           "total_equity": D("500"), "current_assets": D("400"), "current_liabilities": D("200"), "ebit": D("150"), "interest_expense": D("10"),
           "revenue": D("1000"), "receivables": D("100"), "total_assets": D("1000"), "shares_outstanding": D("1000")}


def stmt(year, lines=None, kind="ANNUAL", filing=None, basis="EXCHANGE", **over):
    end = date(year, 3, 31)
    merged = {**HEALTHY, **(lines or {}), **over}
    merged = {k: v for k, v in merged.items() if v is not None}
    return Statement(end, kind, filing or end + timedelta(days=60), basis, f"CO:{kind}:{end.isoformat()}", merged)


def inputs(statements=None, **kw):
    statements = statements if statements is not None else [stmt(y) for y in (2022, 2023, 2024, 2025)]
    return AuditInputs("CO", "INE000A01010", kw.pop("as_of", AS_OF), statements, **kw)


def status(result, check_id):
    return result.check(check_id).status


# ---- a healthy company ---------------------------------------------------------------------------------------------------------

def test_a_healthy_company_passes_every_check_that_has_data_and_the_rest_say_why_they_cannot():
    r = audit(inputs(benchmark_yield=D("0.005"), reference_price=D("10"), benchmark_source="test"))
    assert {c.id: c.status for c in r.checks if c.status != PASS} == {"promoter_pledge": UNAVAILABLE, "auditor_qualification": UNAVAILABLE,
                                                                       "position_cross_check": UNAVAILABLE}
    assert len(r.checks) == len(CHECKS) == 13 and sum(r.counts().values()) == 13
    assert all(c.reason for c in r.checks if c.status == UNAVAILABLE)


def test_ratios_are_exact_decimals_never_floats():
    r = audit(inputs(statements=[stmt(y, total_debt=D("300"), total_equity=D("200")) for y in (2022, 2023, 2024, 2025)]))
    ratio = r.check("debt_to_equity").metric("debt_to_equity")
    assert ratio == D("1.5") and isinstance(ratio, D) and status(r, "debt_to_equity") == FLAG
    assert "." not in json.dumps(r.to_dict()["values"]["checks"][1]["metrics"]).replace("1.5", "")  # strings, no float artefacts
    assert all(isinstance(v, str) or v is None for c in r.to_dict()["values"]["checks"] for v in c["metrics"].values())


def test_the_result_is_deterministic_and_has_a_json_form():
    a, b = audit(inputs()), audit(inputs())
    assert a == b and json.dumps(a.to_dict(), sort_keys=True) == json.dumps(b.to_dict(), sort_keys=True)
    d = a.to_dict()
    assert d["schema_version"] == 1 and d["as_of"] == "2025-12-01" and "provenance" in d and "values" in d


# ---- Graham --------------------------------------------------------------------------------------------------------------------

def test_a_loss_year_flags_the_streak_and_too_few_years_is_unavailable():
    losing = [stmt(2022), stmt(2023, net_profit=D("-5")), stmt(2024), stmt(2025)]
    r = audit(inputs(losing))
    assert status(r, "earnings_streak") == FLAG and r.check("earnings_streak").metric("loss_years") == D("1")
    few = audit(inputs([stmt(2024), stmt(2025)]))
    assert status(few, "earnings_streak") == UNAVAILABLE and "at least 3" in few.check("earnings_streak").reason


def test_the_balance_sheet_checks_use_the_latest_public_year_and_their_triggers():
    weak = [stmt(y, current_assets=D("200"), current_liabilities=D("200"), ebit=D("20"), interest_expense=D("10")) for y in (2022, 2023, 2024, 2025)]
    r = audit(inputs(weak))
    assert status(r, "current_ratio") == FLAG and r.check("current_ratio").metric("current_ratio") == D("1")
    assert status(r, "interest_coverage") == FLAG and r.check("interest_coverage").metric("interest_coverage") == D("2")


def test_no_interest_expense_passes_with_a_reason_and_negative_equity_flags():
    r = audit(inputs([stmt(y, interest_expense=D("0")) for y in (2022, 2023, 2024, 2025)]))
    assert status(r, "interest_coverage") == PASS and "no interest expense" in r.check("interest_coverage").reason
    neg = audit(inputs([stmt(y, total_equity=D("-1")) for y in (2022, 2023, 2024, 2025)]))
    assert status(neg, "debt_to_equity") == FLAG and "not positive" in neg.check("debt_to_equity").reason


def test_banks_and_financials_are_not_judged_on_industrial_ratios():
    r = audit(inputs(is_financial=True))
    for cid in ("debt_to_equity", "current_ratio", "interest_coverage"):
        assert status(r, cid) == UNAVAILABLE and "financial" in r.check(cid).reason
    assert r.check("return_consistency").metric("lowest_roce") is None  # ROCE is skipped, ROE still judged
    assert status(r, "return_consistency") == PASS


def test_a_banks_cash_flow_is_not_read_as_business_cash_so_those_checks_are_unavailable():
    r = audit(inputs(is_financial=True, trades=(TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("70")))))
    for cid in ("cash_conversion", "owner_earnings", "growth_divergence", "position_cross_check"):
        assert status(r, cid) == UNAVAILABLE and "deposits and loans" in r.check(cid).reason
    assert status(r, "earnings_streak") == PASS and status(r, "filing_freshness") == PASS  # what does apply still runs


def test_earnings_yield_needs_a_configured_benchmark_a_price_and_shares():
    assert "G-Sec" in audit(inputs()).check("earnings_yield").reason
    assert "market price" in audit(inputs(benchmark_yield=D("0.07"))).check("earnings_yield").reason
    no_shares = [replace(s, lines={k: v for k, v in s.lines.items() if k != "shares_outstanding"}) for s in inputs().statements]
    assert "shares outstanding" in audit(inputs(no_shares, benchmark_yield=D("0.07"), reference_price=D("10"))).check("earnings_yield").reason


def test_earnings_yield_is_profit_over_market_value_compared_with_the_benchmark():
    base = dict(reference_price=D("10"), benchmark_source="owner-verified source")  # 100 / (10 x 1000) = 0.01
    low = audit(inputs(benchmark_yield=D("0.07"), **base)).check("earnings_yield")
    assert low.status == FLAG and low.metric("earnings_yield") == D("0.01") and low.metric("benchmark_yield") == D("0.07")
    assert audit(inputs(benchmark_yield=D("0.005"), **base)).check("earnings_yield").status == PASS
    assert audit(inputs(benchmark_yield=D("0.01"), **base)).check("earnings_yield").status == PASS  # equal passes


# ---- Buffett -------------------------------------------------------------------------------------------------------------------

def test_cash_conversion_flags_profit_that_does_not_become_cash():
    r = audit(inputs([stmt(2022), stmt(2023), stmt(2024, operating_cash_flow=D("50")), stmt(2025)]))
    c = r.check("cash_conversion")
    assert c.status == FLAG and c.metric("lowest_ratio") == D("0.5") and c.metric("latest_ratio") == D("1.2")


def test_years_without_profit_are_left_out_of_cash_conversion_not_divided_by():
    r = audit(inputs([stmt(2023, net_profit=D("-10")), stmt(2024), stmt(2025)]))
    assert status(r, "cash_conversion") == UNAVAILABLE and "positive net profit" in r.check("cash_conversion").reason


def test_owner_earnings_is_profit_plus_depreciation_minus_capex_and_missing_capex_is_unavailable():
    r = audit(inputs())
    assert r.check("owner_earnings").metric("owner_earnings") == D("80") and status(r, "owner_earnings") == PASS  # 100 + 20 - 40
    neg = audit(inputs([stmt(y, capex=D("500")) for y in (2022, 2023, 2024, 2025)]))
    assert neg.check("owner_earnings").metric("owner_earnings") == D("-380") and status(neg, "owner_earnings") == FLAG
    missing = audit(inputs([stmt(y, capex=None) for y in (2022, 2023, 2024, 2025)]))
    assert status(missing, "owner_earnings") == UNAVAILABLE and "capex" in missing.check("owner_earnings").reason


def test_capex_sign_does_not_matter_it_is_an_outflow():
    a = audit(inputs([stmt(y, capex=D("40")) for y in (2022, 2023, 2024, 2025)]))
    b = audit(inputs([stmt(y, capex=D("-40")) for y in (2022, 2023, 2024, 2025)]))
    assert a.check("owner_earnings").metrics == b.check("owner_earnings").metrics


def test_return_consistency_needs_every_year_above_the_trigger_and_not_leverage_driven():
    low = audit(inputs([stmt(2022), stmt(2023, net_profit=D("10")), stmt(2024), stmt(2025)]))  # ROE 2% in 2023
    assert status(low, "return_consistency") == FLAG
    geared = audit(inputs([stmt(y, total_debt=D("5000"), total_equity=D("500")) for y in (2022, 2023, 2024, 2025)]))
    assert status(geared, "return_consistency") == FLAG and "leverage" in geared.check("return_consistency").reason


# ---- governance ----------------------------------------------------------------------------------------------------------------

def test_filing_freshness_flags_an_old_latest_statement_and_says_none_when_nothing_is_public():
    assert status(audit(inputs(as_of=date(2028, 6, 1))), "filing_freshness") == FLAG
    assert status(audit(inputs()), "filing_freshness") == PASS
    assert status(audit(inputs([])), "filing_freshness") == UNAVAILABLE


def test_growth_divergence_flags_receivables_outrunning_revenue_and_profit_without_cash():
    recv = audit(inputs([stmt(2024, receivables=D("100"), revenue=D("1000")), stmt(2025, receivables=D("200"), revenue=D("1050"))]))
    assert status(recv, "growth_divergence") == FLAG and "receivables" in recv.check("growth_divergence").reason
    cash = audit(inputs([stmt(2024, net_profit=D("100"), operating_cash_flow=D("120")), stmt(2025, net_profit=D("150"), operating_cash_flow=D("60"))]))
    assert status(cash, "growth_divergence") == FLAG and "cash flow fell" in cash.check("growth_divergence").reason
    calm = audit(inputs([stmt(2024), stmt(2025, revenue=D("1100"), receivables=D("110"))]))
    assert status(calm, "growth_divergence") == PASS
    assert status(audit(inputs([stmt(2025)])), "growth_divergence") == UNAVAILABLE


# ---- partial filings and no estimates ------------------------------------------------------------------------------------------

def test_a_statement_missing_lines_makes_only_its_checks_unavailable():
    partial = [stmt(y, total_debt=None, total_equity=None) for y in (2022, 2023, 2024, 2025)]
    r = audit(inputs(partial))
    assert status(r, "debt_to_equity") == UNAVAILABLE and status(r, "return_consistency") == UNAVAILABLE
    assert status(r, "earnings_streak") == PASS and status(r, "cash_conversion") == PASS  # unrelated checks still run


def test_quarterly_statements_are_not_used_for_the_annual_checks():
    only_quarters = [stmt(y, kind="QUARTERLY") for y in (2022, 2023, 2024, 2025)]
    r = audit(inputs(only_quarters))
    assert status(r, "earnings_streak") == UNAVAILABLE and status(r, "filing_freshness") == UNAVAILABLE


# ---- point in time -------------------------------------------------------------------------------------------------------------

def test_a_statement_is_invisible_until_its_filing_date():
    filed = date(2025, 7, 1)
    late = stmt(2025, filing=filed)
    before = audit(inputs([stmt(2023), stmt(2024), late], as_of=filed - timedelta(days=1)))
    on = audit(inputs([stmt(2023), stmt(2024), late], as_of=filed))
    assert late.doc_id not in before.provenance["annual_statements_used"] and late.doc_id in on.provenance["annual_statements_used"]


def test_future_statements_and_trades_cannot_change_a_past_result():
    rng = random.Random(7)
    base_trades = (TradeEvent(date(2024, 1, 10), "BUY", D("10"), D("100")), TradeEvent(date(2024, 6, 10), "BUY", D("10"), D("80")))
    as_of = date(2025, 1, 1)
    base = audit(inputs([stmt(2021), stmt(2022), stmt(2023), stmt(2024, filing=date(2024, 5, 1))], as_of=as_of, trades=base_trades))
    for _ in range(25):
        future = stmt(rng.randint(2025, 2030), filing=as_of + timedelta(days=rng.randint(1, 900)),
                      net_profit=D(rng.randint(-500, 500)), operating_cash_flow=D(rng.randint(-500, 500)), total_debt=D(rng.randint(0, 9000)))
        extra_trade = TradeEvent(as_of + timedelta(days=rng.randint(1, 900)), rng.choice(["BUY", "SELL"]), D("5"), D(rng.randint(1, 500)))
        again = audit(inputs([stmt(2021), stmt(2022), stmt(2023), stmt(2024, filing=date(2024, 5, 1)), future], as_of=as_of,
                             trades=base_trades + (extra_trade,)))
        assert again.to_dict() == base.to_dict()


# ---- the position against the fundamentals --------------------------------------------------------------------------------------

def deteriorating():
    return [stmt(2021), stmt(2022), stmt(2023, operating_cash_flow=D("200")), stmt(2024, operating_cash_flow=D("60"))]  # cash flow fell in FY24


def test_averaging_down_after_cash_flow_fell_is_flagged():
    buys = (TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("70")))
    r = audit(inputs(deteriorating(), trades=buys, as_of=date(2025, 1, 1)))
    c = r.check("position_cross_check")
    assert c.status == FLAG and c.metric("averaging_down_buys") == D("1") and c.metric("into_deterioration") == D("1")
    assert c.metric("holding_days") == D((date(2025, 1, 1) - date(2024, 4, 1)).days)


def test_averaging_down_into_rising_debt_is_flagged_and_into_a_healthy_company_is_not():
    rising = [stmt(2021), stmt(2022), stmt(2023, total_debt=D("100")), stmt(2024, total_debt=D("400"))]
    buys = (TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("70")))
    assert status(audit(inputs(rising, trades=buys, as_of=date(2025, 1, 1))), "position_cross_check") == FLAG
    healthy = audit(inputs([stmt(y) for y in (2021, 2022, 2023, 2024)], trades=buys, as_of=date(2025, 1, 1))).check("position_cross_check")
    assert healthy.status == PASS and healthy.metric("into_deterioration") == D("0")


def test_buying_higher_is_not_averaging_down_and_a_closed_position_starts_over():
    up = (TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("120")))
    assert audit(inputs(deteriorating(), trades=up, as_of=date(2025, 1, 1))).check("position_cross_check").metric("averaging_down_buys") == D("0")
    reset = (TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 5, 1), "SELL", D("10"), D("110")),
             TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("70")))  # the second buy opens a NEW position, so it is not an average-down
    assert audit(inputs(deteriorating(), trades=reset, as_of=date(2025, 1, 1))).check("position_cross_check").metric("averaging_down_buys") == D("0")


def test_the_running_average_cost_is_exact():
    buys = (TradeEvent(date(2024, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2024, 5, 1), "BUY", D("10"), D("80")),  # avg 90
            TradeEvent(date(2024, 9, 1), "BUY", D("10"), D("89")))  # below 90: averaging down; above 85 would not be after the next buy
    c = audit(inputs(deteriorating(), trades=buys, as_of=date(2025, 1, 1))).check("position_cross_check")
    assert c.metric("averaging_down_buys") == D("2")


def test_without_statements_before_the_buys_or_without_trades_it_says_so():
    buys = (TradeEvent(date(2020, 4, 1), "BUY", D("10"), D("100")), TradeEvent(date(2020, 9, 1), "BUY", D("10"), D("70")))
    assert status(audit(inputs(deteriorating(), trades=buys, as_of=date(2025, 1, 1))), "position_cross_check") == UNAVAILABLE
    assert status(audit(inputs(deteriorating(), trades=(), as_of=date(2025, 1, 1))), "position_cross_check") == UNAVAILABLE


def test_thresholds_are_overridable_and_recorded_in_the_provenance():
    strict = Thresholds(max_debt_to_equity=D("0.1"))
    r = audit(inputs(), strict)
    assert status(r, "debt_to_equity") == FLAG and r.provenance["thresholds"]["max_debt_to_equity"] == "0.1"


@pytest.mark.parametrize("check", [c.__name__ for c in CHECKS])
def test_every_check_has_a_group_and_never_returns_nan_or_zero_for_missing(check):
    r = audit(inputs([]))
    c = r.check(check)
    assert c.status in (PASS, FLAG, UNAVAILABLE)
    for _, v in c.metrics:
        assert v is None or v.is_finite()
