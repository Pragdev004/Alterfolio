from decimal import Decimal
from uuid import UUID

from app.domain.instrument import Instrument


class LedgerError(Exception):
    """Base for rule violations raised by the ledger and holdings services."""

    code = "ledger_error"


class OversellError(LedgerError):
    code = "oversell"

    def __init__(self, instrument: Instrument, trade_id: UUID, held: Decimal, requested: Decimal):
        self.instrument = instrument
        self.trade_id = trade_id
        self.held = held
        self.requested = requested
        super().__init__(
            f"sell of {requested} {instrument.symbol} ({instrument.exchange.value}) exceeds held {held}"
        )


class CorporateActionError(LedgerError):
    code = "corporate_action_invalid"

    def __init__(self, isin: str, ex_date, held: Decimal, adjusted: Decimal):
        self.isin = isin
        super().__init__(
            f"corporate action {isin} ex {ex_date} turns {held} shares into {adjusted}: not a whole number of shares "
            "(cash in lieu is not modelled); review the action"
        )


class InvalidPanLedgerError(LedgerError):
    code = "invalid_pan"

    def __init__(self) -> None:  # the message never contains the value that was typed
        super().__init__("not a valid PAN (expected 10 characters: 5 letters, 4 digits, then 1 letter)")


class SourceNotFoundError(LedgerError):
    code = "source_not_found"

    def __init__(self, what: str = "source"):
        super().__init__(f"{what} not found")


class InvalidSourceInputError(LedgerError):
    code = "invalid_source_input"


class InvalidBreakdownInputError(LedgerError):
    code = "invalid_breakdown_input"


class BatchNotFoundError(LedgerError):
    code = "batch_not_found"

    def __init__(self) -> None:
        super().__init__("import batch not found")


class AlreadySupersededError(LedgerError):
    code = "already_superseded"

    def __init__(self, trade_id: UUID):
        self.trade_id = trade_id
        super().__init__(f"trade {trade_id} is already superseded; correct the latest row instead")


class TradeNotFoundError(LedgerError):
    code = "trade_not_found"

    def __init__(self, trade_id: UUID):
        self.trade_id = trade_id
        super().__init__("trade not found")


class AnalysisTripNotFoundError(LedgerError):
    """The trip id is not among this user's round trips in the analysis for that day."""

    code = "analysis_trip_not_found"

    def __init__(self, trip_id: str):
        self.trip_id = trip_id
        super().__init__("trip not found in this analysis")


class InvalidTradeError(LedgerError):
    code = "invalid_trade"


class NumericLimitError(InvalidTradeError):
    """A trade or running total would leave the range the Decimal calculations can represent exactly."""

    code = "numeric_limit_exceeded"


class DuplicateTradeError(LedgerError):
    """The user already has an original trade with this (broker, broker_trade_id)."""

    code = "duplicate_trade"

    def __init__(self, broker: str, broker_trade_id: str, existing_trade_id: UUID | None = None):
        self.existing_trade_id = existing_trade_id
        super().__init__(f"a trade with broker {broker!r} and broker_trade_id {broker_trade_id!r} already exists")


class InvalidImportFileError(LedgerError):
    """File-level import failure (transport, encoding, header, limits). Nothing is persisted."""

    code = "invalid_import_file"


class LedgerBusyError(LedgerError):
    """Another write holds this user's ledger lock; nothing was written. Retry later (409)."""

    code = "ledger_busy"

    def __init__(self) -> None:
        super().__init__("another ledger write is in progress for this user; retry shortly")


class HistoricalValuationUnsupportedError(LedgerError):
    """Valuation is current-only: the provider cannot supply historical quotes, so none are invented."""

    code = "historical_valuation_unsupported"

    def __init__(self) -> None:
        super().__init__("portfolio valuation is current-only; as_of is not supported on /portfolio/summary")


class AsOfNotSealedError(LedgerError):
    """The as-of day is today or later (exchange-local): its bars are not complete, so no analysis is run."""

    code = "as_of_not_sealed"

    def __init__(self, as_of):
        self.as_of = as_of
        super().__init__(f"as_of {as_of} must be before today's exchange-local date")


class CasImportError(LedgerError):
    """A CAS statement could not be imported. `code` comes from the parser port; the message is fixed text (never the password)."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)
