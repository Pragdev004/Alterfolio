"""Shared fakes for the Feature 034 sign-in tests: a recording sender and a clock that only moves when told."""
from datetime import datetime, timedelta

from app.domain.auth import Channel, OtpDeliveryError
from tests.conftest import T0

SECRET = "test-auth-secret"


class FakeSender:
    """Satisfies services.auth.OtpSender. Records what would have been delivered; can be told to fail."""

    def __init__(self, *, dev_mode: bool = False) -> None:
        self.dev_mode = dev_mode
        self.sent: list[tuple[Channel, str, str]] = []
        self.fail_with: OtpDeliveryError | None = None

    def send(self, channel: Channel, identifier: str, code: str) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append((channel, identifier, code))

    @property
    def last_code(self) -> str:
        return self.sent[-1][2]


class MutableClock:
    def __init__(self, start: datetime = T0 + timedelta(days=1)) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw) -> None:
        self.now += timedelta(**kw)
