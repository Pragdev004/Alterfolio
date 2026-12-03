"""Feature 021: the benchmark yield config ships empty and fails loudly when half-filled."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.benchmarks_config import load_benchmarks

SHIPPED = Path(__file__).resolve().parents[1] / "config" / "benchmarks.toml"


def write(tmp_path, body):
    p = tmp_path / "b.toml"
    p.write_text(body, encoding="utf-8")
    return p


def test_the_shipped_file_loads_and_is_all_or_nothing():
    """Not pinned to a value: the owner fills it (it first shipped empty). Either nothing is configured, or all three fields are valid."""
    cfg = load_benchmarks(SHIPPED)
    if cfg.gsec_10y_yield is None:
        assert cfg.verified_on is None and cfg.source == ""
    else:
        assert Decimal(0) < cfg.gsec_10y_yield < Decimal(1) and cfg.verified_on is not None and cfg.source.strip()


def test_a_missing_file_configures_nothing(tmp_path):
    assert load_benchmarks(tmp_path / "nope.toml").gsec_10y_yield is None


def test_a_filled_file_loads_exact_decimals(tmp_path):
    cfg = load_benchmarks(write(tmp_path, 'gsec_10y_yield = "0.068"\nbenchmark_source = "CCIL"\nverified_on = "2026-12-01"\n'))
    assert cfg.gsec_10y_yield == Decimal("0.068") and cfg.source == "CCIL" and cfg.verified_on == date(2026, 12, 1)


@pytest.mark.parametrize("body", [
    'gsec_10y_yield = "0.068"\nbenchmark_source = ""\nverified_on = ""\n',          # half filled
    'gsec_10y_yield = 0.068\nbenchmark_source = "x"\nverified_on = "2026-12-01"\n',   # unquoted number
    'gsec_10y_yield = "6.8"\nbenchmark_source = "x"\nverified_on = "2026-12-01"\n',   # a percent, not a ratio
    'gsec_10y_yield = "abc"\nbenchmark_source = "x"\nverified_on = "2026-12-01"\n',
    'gsec_10y_yield = "0.068"\nbenchmark_source = "x"\nverified_on = "soon"\n',
    'gsec_10y_yield = ""\nbenchmark_source = ""\nverified_on = ""\nextra = "y"\n',
])
def test_a_bad_file_fails_loudly(tmp_path, body):
    with pytest.raises(ValueError):
        load_benchmarks(write(tmp_path, body))
