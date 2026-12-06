"""Feature 033: the words and shapes for the broker screens. The frontend prints these strings and formats nothing."""

from app.domain.display import format_datetime_ist
from app.schemas.brokers import BrokerOut, GuideCopyOut, GuideStepOut, SyncOut
from app.schemas.imports import RejectedRowOut
from app.services.broker_sessions import SyncSummary
from app.services.broker_sync import BrokerStatus, SyncResult


def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def sync_sentence(imported: int, duplicates: int, rejected: int, ignored: int) -> str:
    parts = [f"{_n(imported, 'new trade', 'new trades')} added", f"{duplicates} already in your ledger"]
    if rejected:
        parts.append(f"{_n(rejected, 'trade', 'trades')} not stored (see why below)")
    if ignored:
        parts.append(f"{_n(ignored, 'non-equity trade', 'non-equity trades')} left out")
    return ", ".join(parts) + "."


def reconnect_sentence(name: str, reason: str | None) -> str | None:
    if reason == "expired":
        return f"Your {name} login has expired. Reconnect to keep syncing."
    if reason == "daily":
        return f"{name} logins end every morning, so yours has probably expired. Reconnect to keep syncing."
    return None


def present_broker(s: BrokerStatus, redirect_uri: str) -> BrokerOut:
    last: SyncSummary | None = s.last_sync
    return BrokerOut(
        code=s.info.code, name=s.info.name, auth=s.info.auth, fields=list(s.info.fields), history_days=s.info.history_days,
        limit_text=s.info.limit_text, setup_text=s.info.setup_text, setup_url=s.info.setup_url, redirect_uri=redirect_uri,
        configured=s.configured, connected=s.connected,
        connected_text=None if s.connected_at is None else f"Authorised {format_datetime_ist(s.connected_at)}",
        last_sync_text=None if last is None else f"Last sync {format_datetime_ist(last.at)}: "
        + sync_sentence(last.imported, last.duplicates, last.rejected_total, last.ignored),
        own_app_guide=[GuideStepOut(title=g.title, body=g.body, url=g.url,
                                    copies=[GuideCopyOut(label=lbl, value=val.replace("{redirect_uri}", redirect_uri)) for lbl, val in g.copy])
                       for g in s.info.own_app_guide],
        history_url=s.info.history_url, history_text=s.info.history_help,
        needs_reconnect=s.reconnect is not None, reconnect_text=reconnect_sentence(s.info.name, s.reconnect),
    )


def present_sync(r: SyncResult) -> SyncOut:
    i = r.imported
    return SyncOut(
        import_batch_id=i.import_batch_id, imported=i.imported, duplicates=i.duplicates, rejected_total=i.rejected_total,
        rejected=[RejectedRowOut(row=x.line, code=x.code, message=x.message) for x in i.rejected], ignored=r.ignored,
        text=sync_sentence(i.imported, i.duplicates, i.rejected_total, r.ignored), notes=list(r.notes),
    )
