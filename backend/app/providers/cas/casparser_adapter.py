"""Feature 020: the one place that knows `casparser` (MIT). The library is optional (extra `cas`) and imported only when used.

Everything the library returns about the person (name, email, mobile, address) is dropped here. Any failure becomes a `CasError`
with fixed text raised `from None`, so neither the password nor the file content can reach a log or a response.
"""

import io
from datetime import date, datetime
from decimal import Decimal

from app.domain.pan import InvalidPanError, mask_pan
from app.providers.cas.port import CasError, CasHolding, CasStatement

NOT_INSTALLED = CasError("cas_not_available", "CAS import needs the optional `cas` extra (pip install -e \".[cas]\")")


def _day(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                continue
    return None


def _dec(value) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _masked(pans: set[str]) -> tuple[str | None, bool]:
    """(masked PAN, conflict). One distinct valid PAN gives its masked form; none gives None; several is a conflict, keep none."""
    masked = set()
    for raw in pans:
        try:
            masked.add(mask_pan(raw))
        except InvalidPanError:
            continue
    return (next(iter(masked)), False) if len(masked) == 1 else (None, len(masked) > 1)


class CasparserAdapter:
    def parse(self, content: bytes, password: str) -> CasStatement:
        try:
            import casparser  # noqa: PLC0415 (optional dependency)
            from casparser.exceptions import IncorrectPasswordError  # noqa: PLC0415
        except ImportError:
            raise NOT_INSTALLED from None
        try:
            data = casparser.read_cas_pdf(io.BytesIO(content), password)
        except IncorrectPasswordError:
            raise CasError("cas_wrong_password", "the statement could not be unlocked with that password") from None
        except Exception:  # any other library failure: fixed text, no chaining (the cause may quote file content)
            raise CasError("cas_unreadable", "the file is not a readable CAS statement") from None
        return self.map(data)

    def map(self, data) -> CasStatement:
        period = getattr(data, "statement_period", None)
        warnings = list(getattr(data, "parse_warnings", None) or [])
        holdings: list[CasHolding] = []
        pans: set[str] = set()
        label = "CAS statement"
        for folio in getattr(data, "folios", None) or []:  # CAMS / KFintech mutual-fund statement
            label = "CAMS/KFintech"
            if folio.PAN:
                pans.add(folio.PAN)
            for scheme in folio.schemes:
                if not scheme.isin or scheme.close is None or scheme.valuation is None:
                    warnings.append("a scheme without an ISIN or closing balance was skipped")
                    continue
                holdings.append(CasHolding(scheme.isin, scheme.scheme, "MUTUAL_FUND", Decimal(scheme.close), _dec(scheme.valuation.nav),
                                           Decimal(scheme.valuation.value), _day(scheme.valuation.date)))
        for account in getattr(data, "accounts", None) or []:  # NSDL / CDSL demat statement
            label = "NSDL/CDSL demat"
            for e in account.equities:
                holdings.append(CasHolding(e.isin, e.name or e.symbol or e.isin, "EQUITY", Decimal(e.num_shares), _dec(e.price), Decimal(e.value), None))
            for m in account.mutual_funds:
                holdings.append(CasHolding(m.isin, m.name or m.isin, "MUTUAL_FUND", Decimal(m.balance), _dec(m.nav), Decimal(m.value), None))
            for b in account.bonds:
                holdings.append(CasHolding(b.isin, b.name or b.isin, "BOND", Decimal(b.num_bonds), _dec(b.market_price), Decimal(b.value), None))
        pan_masked, conflict = _masked(pans)
        if conflict:
            warnings.append("the statement names more than one PAN, so none was kept")
        return CasStatement(label, _day(getattr(period, "from_", None)), _day(getattr(period, "to", None)), pan_masked,
                            tuple(holdings), tuple(warnings))
