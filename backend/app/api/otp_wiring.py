"""Chooses the code sender from settings. Composition root only: `api/main.py` calls it, services never import an adapter."""
from pydantic import SecretStr

from app.config import Settings
from app.providers.otp.console import ConsoleOtpSender
from app.providers.otp.live import LiveOtpSender
from app.providers.otp.smtp import SmtpEmailSender
from app.providers.otp.twilio_sms import TwilioSmsSender


def _plain(secret: SecretStr | None) -> str | None:
    return secret.get_secret_value() if secret is not None else None


def build_sender(settings: Settings):
    if settings.otp_provider == "console":
        return ConsoleOtpSender()
    if settings.otp_provider != "live":
        raise RuntimeError("ALTERFOLIO_OTP_PROVIDER must be 'console' or 'live'")
    email = None
    if settings.smtp_host and settings.smtp_from:
        email = SmtpEmailSender(settings.smtp_host, settings.smtp_port, settings.smtp_user, _plain(settings.smtp_password), settings.smtp_from)
    sms = None
    if settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from:
        sms = TwilioSmsSender(settings.twilio_account_sid, _plain(settings.twilio_auth_token) or "", settings.twilio_from)
    return LiveOtpSender(email=email, sms=sms)
