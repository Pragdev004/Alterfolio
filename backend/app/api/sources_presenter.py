"""Feature 018: wording for the registry. Statuses are derived; text never claims a sync that did not happen."""

from app.domain.display import format_date
from app.domain.sources import STALE_AFTER_DAYS, SourceKind
from app.models.source import Profile
from app.schemas.sources import SourceProfileOut, SourceOut
from app.services.sources import SourceState

_STATUS_TEXT = {
    "CURRENT": "Updated within the last {days} days.",
    "STALE": "Not updated for more than {days} days; the figure is as last entered.",
    "NO_DATA": "Nothing has been uploaded or entered yet.",
}


def present_source(st: SourceState) -> SourceOut:
    s = st.source
    kind = SourceKind(s.kind)
    basis = f"As you entered, on {format_date(st.latest.as_of)}." if st.latest is not None else (
        "Its value comes from your uploaded trades." if kind is SourceKind.BROKER and s.broker_code else "No balance entered.")
    return SourceOut(
        id=s.id, profile_id=s.profile_id, kind=kind, name=s.name, broker_code=s.broker_code,
        side="LIABILITY" if kind.is_liability else "ASSET", status=st.status,
        status_text=_STATUS_TEXT[st.status].format(days=STALE_AFTER_DAYS), last_updated_at=st.last_updated_at,
        balance=None if st.latest is None else st.latest.amount, balance_as_of=None if st.latest is None else st.latest.as_of,
        basis_text=basis)


def present_profiles(profiles: list[Profile], states: list[SourceState]) -> list[SourceProfileOut]:
    return [SourceProfileOut(id=p.id, label=p.label, pan_masked=p.pan_masked,
                       sources=[present_source(st) for st in states if st.source.profile_id == p.id]) for p in profiles]
