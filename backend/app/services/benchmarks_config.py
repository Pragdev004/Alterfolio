"""Loader for config/benchmarks.toml (Feature 021). Strict: the three fields are all empty (nothing configured) or all filled and valid.
Nothing is assumed: an empty file means the earnings-yield check says it has no verified benchmark."""

import tomllib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

_KEYS = {"gsec_10y_yield", "benchmark_source", "verified_on"}


@dataclass(frozen=True)
class BenchmarkConfig:
    gsec_10y_yield: Decimal | None  # a ratio: 0.068 is 6.8%
    source: str
    verified_on: date | None


def load_benchmarks(path: Path) -> BenchmarkConfig:
    path = Path(path)
    if not path.exists():
        return BenchmarkConfig(None, "", None)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if extra := set(data) - _KEYS:
        raise ValueError(f"{path.name}: unknown key(s) {sorted(extra)}")
    raw = {k: data.get(k, "") for k in _KEYS}
    if not all(isinstance(v, str) for v in raw.values()):
        raise ValueError(f"{path.name}: every value must be a quoted string")
    filled = {k: v.strip() for k, v in raw.items() if v.strip()}
    if not filled:
        return BenchmarkConfig(None, "", None)
    if len(filled) != 3:
        raise ValueError(f"{path.name}: fill all of {sorted(_KEYS)} or leave all empty (found only {sorted(filled)})")
    try:
        yield_ = Decimal(filled["gsec_10y_yield"])
        verified = date.fromisoformat(filled["verified_on"])
    except (InvalidOperation, ValueError):
        raise ValueError(f"{path.name}: gsec_10y_yield must be a decimal such as \"0.068\" and verified_on a date YYYY-MM-DD") from None
    if not (Decimal(0) < yield_ < Decimal(1)):
        raise ValueError(f"{path.name}: gsec_10y_yield must be a ratio between 0 and 1 (6.8% is \"0.068\")")
    return BenchmarkConfig(yield_, filled["benchmark_source"], verified)
