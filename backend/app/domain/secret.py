"""A value that must never be printed, logged or serialised by accident (an API secret, an access token). Stdlib only."""


class Secret:
    """Held in memory. `repr` and `str` never show the value; `reveal()` is the one explicit way to read it."""

    __slots__ = ("_v",)

    def __init__(self, value: str) -> None:
        self._v = value

    def reveal(self) -> str:
        return self._v

    def __repr__(self) -> str:
        return "Secret(***)"

    __str__ = __repr__

    def __bool__(self) -> bool:
        return bool(self._v)
