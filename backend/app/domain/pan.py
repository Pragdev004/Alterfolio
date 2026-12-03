"""PAN handling (Feature 018). Stdlib only. The raw PAN exists only inside `mask_pan`'s argument: it is never stored, hashed,
logged, returned or put into an error message. Callers keep the masked form (XXXXX1234F) and drop the raw value at once."""

import re

# 4th character = holder type: P person, C company, H HUF, F firm, A association, T trust, B body of individuals, L local authority,
# J artificial juridical person, G government.
_PAN = re.compile(r"^[A-Z]{3}[PCHFATBLJG][A-Z][0-9]{4}[A-Z]$")


class InvalidPanError(ValueError):
    """The text is not a PAN. The message never contains the value."""

    def __init__(self) -> None:
        super().__init__("not a valid PAN (expected 10 characters: 5 letters, 4 digits, then 1 letter)")


def mask_pan(raw: str) -> str:
    """'ABCPD1234E' -> 'XXXXX1234E'. Case and surrounding spaces are tolerated; anything else raises InvalidPanError."""
    candidate = raw.strip().upper() if isinstance(raw, str) else ""
    if not _PAN.match(candidate):
        raise InvalidPanError()
    return "XXXXX" + candidate[5:]
