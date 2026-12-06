import logging
import sys

from app.domain.auth import Channel, mask_identifier

LOGGER_NAME = "alterfolio.otp"


class ConsoleOtpSender:
    """Zero-cost local mode: the code is written to the server window, so no SMS or email account is needed.

    Never use it on a server other people can reach: anyone who can read the log can sign in as the owner.
    """

    dev_mode = True

    def __init__(self) -> None:
        self._log = logging.getLogger(LOGGER_NAME)
        if not self._log.handlers:
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._log.addHandler(handler)

    def send(self, channel: Channel, identifier: str, code: str) -> None:
        self._log.warning("[Alterfolio dev sign-in] code %s for %s (%s). Valid 10 minutes.", code, mask_identifier(channel, identifier), channel.value)
