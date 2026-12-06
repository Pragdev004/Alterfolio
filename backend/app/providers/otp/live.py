from app.domain.auth import Channel, OtpDeliveryError


class LiveOtpSender:
    """Routes a code to the email or SMS adapter. A channel with no credentials says so instead of failing quietly."""

    dev_mode = False

    def __init__(self, *, email=None, sms=None) -> None:
        self._email, self._sms = email, sms

    def send(self, channel: Channel, identifier: str, code: str) -> None:
        if channel is Channel.EMAIL:
            if self._email is None:
                raise OtpDeliveryError("channel_not_configured", "Sign-in codes by email are not set up on this server.")
            self._email.send_email(identifier, code)
        else:
            if self._sms is None:
                raise OtpDeliveryError("channel_not_configured", "Sign-in codes by text message are not set up on this server.")
            self._sms.send_sms(identifier, code)
