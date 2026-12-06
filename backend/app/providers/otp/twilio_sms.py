import base64
import urllib.request
from urllib.parse import urlencode

from app.domain.auth import OTP_TTL, OtpDeliveryError

FAILED = "The sign-in text message could not be sent. Try again in a moment."
MINUTES = OTP_TTL.seconds // 60


class TwilioSmsSender:
    """Sends the code through the Twilio Messages API (stdlib only). India needs an approved sender id at Twilio or the carrier may drop it."""

    def __init__(self, account_sid: str, auth_token: str, from_number: str, *, opener=urllib.request.urlopen, timeout: int = 10) -> None:
        self._sid, self._token, self._from, self._opener, self._timeout = account_sid, auth_token, from_number, opener, timeout

    def send_sms(self, to: str, code: str) -> None:
        body = urlencode({"To": to, "From": self._from, "Body": f"Alterfolio sign-in code: {code}. Valid {MINUTES} minutes. Do not share it."}).encode()
        request = urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{self._sid}/Messages.json", data=body, method="POST")
        request.add_header("Authorization", "Basic " + base64.b64encode(f"{self._sid}:{self._token}".encode()).decode())
        request.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with self._opener(request, timeout=self._timeout) as response:
                if not 200 <= response.status < 300:
                    raise OtpDeliveryError("delivery_failed", FAILED)
        except OtpDeliveryError:
            raise
        except (OSError, ValueError):  # URLError, HTTPError and timeouts are all OSError
            raise OtpDeliveryError("delivery_failed", FAILED) from None
