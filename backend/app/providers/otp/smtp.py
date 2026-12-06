import smtplib
import ssl
from email.message import EmailMessage

from app.domain.auth import OTP_TTL, OtpDeliveryError

FAILED = "The sign-in email could not be sent. Try again in a moment."
MINUTES = OTP_TTL.seconds // 60


class SmtpEmailSender:
    """Sends the code by SMTP (Gmail: smtp.gmail.com, port 587, an App Password). Failures never carry a server message."""

    def __init__(self, host: str, port: int, username: str | None, password: str | None, from_address: str, *,
                 timeout: int = 10, smtp_cls=smtplib.SMTP, smtp_ssl_cls=smtplib.SMTP_SSL) -> None:
        self._host, self._port, self._user, self._password, self._from = host, port, username, password, from_address
        self._timeout, self._smtp_cls, self._ssl_cls = timeout, smtp_cls, smtp_ssl_cls

    def send_email(self, to: str, code: str) -> None:
        try:
            msg = EmailMessage()  # assigning a header that contains a line break raises ValueError, so an address cannot add one
            msg["Subject"] = "Your Alterfolio sign-in code"
            msg["From"] = self._from
            msg["To"] = to
            msg.set_content(f"Your Alterfolio sign-in code is {code}.\n\nIt works for {MINUTES} minutes. If you did not ask for it, ignore this email: "
                            "nobody can sign in without the code.\n")
            implicit_tls = self._port == 465
            client = (self._ssl_cls if implicit_tls else self._smtp_cls)(self._host, self._port, timeout=self._timeout)
            with client as smtp:
                if not implicit_tls:
                    smtp.starttls(context=ssl.create_default_context())
                if self._user:
                    smtp.login(self._user, self._password or "")
                smtp.send_message(msg)
        except (smtplib.SMTPException, OSError, ValueError):
            raise OtpDeliveryError("delivery_failed", FAILED) from None
