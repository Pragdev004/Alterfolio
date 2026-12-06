"""Feature 033: the list of brokers the app can connect. Adding a broker is one line here plus its adapter module; composed in api/main.py."""

from collections.abc import Mapping

from app.providers.broker.port import BrokerConnector, HttpJson
from app.providers.broker.zerodha import ZerodhaConnector


def default_connectors(http: HttpJson) -> Mapping[str, BrokerConnector]:
    connectors = (ZerodhaConnector(http),)  # Upstox, Fyers and Groww join here in later phases
    return {c.info.code: c for c in connectors}
