"""Loader for config/statutory_charges.toml (Feature 017). Strict: unknown keys, unquoted numbers and duplicate periods fail loudly."""

import tomllib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.domain.enums import Exchange
from app.domain.statutory_charges import ChargeRates

_PERIOD_KEYS = {"effective_from", "stt_buy_pct", "stt_sell_pct", "stamp_buy_pct", "sebi_pct", "gst_pct", "brokerage_pct",
                "exchange_txn_pct_nse", "exchange_txn_pct_bse", "dp_sell_per_isin_day"}


@dataclass(frozen=True)
class ChargesConfig:
    periods: tuple[ChargeRates, ...]
    verified_on: date | None  # None: the owner has not verified the rates
    source: str

    @property
    def dp_included(self) -> bool:
        return any(p.dp_sell_per_isin_day > 0 for p in self.periods)


def _dec(path: str, n: int, key: str, value) -> Decimal:
    if not isinstance(value, str):
        raise ValueError(f"{path} period #{n}: {key} must be a quoted string, e.g. \"0.1\"")
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{path} period #{n}: {key} is not a number") from exc


def load_charges_config(path: Path) -> ChargesConfig | None:
    """None when the file does not exist (charges are then unavailable, never assumed)."""
    path = Path(path)
    if not path.exists():
        return None
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    verified = data.get("verified_on", "")
    if not isinstance(verified, str):
        raise ValueError(f"{path.name}: verified_on must be a quoted string")
    periods = []
    for n, row in enumerate(data.get("period", []), 1):
        if set(row) != _PERIOD_KEYS:
            raise ValueError(f"{path.name} period #{n}: keys must be exactly {sorted(_PERIOD_KEYS)}")
        d = {k: _dec(path.name, n, k, row[k]) for k in _PERIOD_KEYS - {"effective_from"}}
        periods.append(ChargeRates(
            effective_from=date.fromisoformat(str(row["effective_from"])), stt_buy_pct=d["stt_buy_pct"], stt_sell_pct=d["stt_sell_pct"],
            stamp_buy_pct=d["stamp_buy_pct"], sebi_pct=d["sebi_pct"], gst_pct=d["gst_pct"], brokerage_pct=d["brokerage_pct"],
            exchange_txn_pct=((Exchange.NSE, d["exchange_txn_pct_nse"]), (Exchange.BSE, d["exchange_txn_pct_bse"])),
            dp_sell_per_isin_day=d["dp_sell_per_isin_day"]))
    if len({p.effective_from for p in periods}) != len(periods):
        raise ValueError(f"{path.name}: two periods share an effective_from date")
    return ChargesConfig(tuple(sorted(periods, key=lambda p: p.effective_from)),
                         date.fromisoformat(verified) if verified.strip() else None, str(data.get("source", "")))
