"""Feature 033: the one httpx user for every broker adapter, so a new broker never needs a new network file.

JSON numbers are read as `Decimal` exactly as written (no float ever exists). Error text is fixed per failure code: it never holds
a URL, header, key, secret, token or response body.
"""

import json
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import httpx

from app.providers.broker.port import (
    BAD_CREDENTIALS, RATE_LIMITED, REJECTED, TOKEN_EXPIRED, UNAVAILABLE, UNEXPECTED_RESPONSE, BrokerFailure,
)

_TIMEOUT_SECONDS = 10


class BrokerHttp:
    def __init__(self, *, transport: httpx.BaseTransport | None = None) -> None:
        self._transport = transport  # tests pass a MockTransport; a real run uses the network

    def get(self, url: str, *, headers: Mapping[str, str], params: Mapping[str, str] | None = None) -> Any | BrokerFailure:
        return self._send("GET", url, headers=headers, params=params)

    def post_form(self, url: str, *, headers: Mapping[str, str], data: Mapping[str, str]) -> Any | BrokerFailure:
        return self._send("POST", url, headers=headers, data=data)

    def _send(self, method: str, url: str, **kwargs) -> Any | BrokerFailure:
        try:
            with httpx.Client(timeout=_TIMEOUT_SECONDS, follow_redirects=False, transport=self._transport) as client:
                response = client.request(method, url, **kwargs)
        except httpx.HTTPError:
            return BrokerFailure.of(UNAVAILABLE)
        status = response.status_code
        if status == 429:
            return BrokerFailure.of(RATE_LIMITED)
        if status in (401, 403):
            return BrokerFailure.of(TOKEN_EXPIRED)
        if 500 <= status < 600:
            return BrokerFailure.of(UNAVAILABLE)
        if status >= 400:
            return BrokerFailure.of(BAD_CREDENTIALS if status in (400, 404) else REJECTED)
        try:
            return json.loads(response.text, parse_float=Decimal)
        except ValueError:
            return BrokerFailure.of(UNEXPECTED_RESPONSE)
