"""Feature 018: the shareable audit card, assembled from output the other presenters already built (so wording and rounding
cannot drift) plus the charges report. Nothing identifying goes on the card."""

from app.api import analysis_presenter as present
from app.domain import display as fmt
from app.domain.display import format_date
from app.schemas.audit import CardLineOut, CardOut
from app.services.analysis_view import AnalysisView
from app.services.charges import ChargesReport, realized_totals

_BIAS_WORDS = {"DISPOSITION": "Disposition effect cost", "CHASING": "Chasing cost", "OVERTRADING": "Overtrading cost"}
FOOTER = "Educational, not financial advice. Nothing here predicts future returns."


def _inr(value) -> str:
    return fmt.number(value, "inr")["display"]


def _versus(label: str, summary: dict) -> CardLineOut:
    excess = summary["mean_excess"]
    if excess.get("value") is None:
        return CardLineOut(label=label, value=fmt.UNAVAILABLE, note=summary["sample"]["text"] or excess.get("reason_text") or excess.get("unavailable_reason"))
    words = summary.get("mean_excess_direction_text")
    return CardLineOut(label=label, value=excess["display"], note=f"{words}; {summary['trips_used']} trips; heuristic" if words else f"{summary['trips_used']} trips; heuristic")


def present_card(view: AnalysisView, report: ChargesReport, import_warning: str | None, gap_text: str | None, confidence_text: str) -> CardOut:
    b = present.biases(view, False)
    t = present.trips(view, False)
    profile = b["profile"]
    archetype = profile["archetype_id"] or fmt.UNAVAILABLE
    lines = [CardLineOut(label="Behaviour archetype", value=archetype.replace("_", " ") if profile["archetype_id"] else fmt.UNAVAILABLE,
                         note=None if profile["archetype_id"] else profile["reason_text"])]
    for bias in b["biases"]:
        cost = bias["cost_inr"]
        shown = cost.get("display", fmt.UNAVAILABLE)
        lines.append(CardLineOut(label=_BIAS_WORDS.get(bias["kind"], bias["kind"].title()), value=shown,
                                 note=None if cost.get("value") is not None else (cost.get("reason_text") or cost.get("unavailable_reason"))))
    total = report.totals["total"] if report.totals else None
    lines.append(CardLineOut(label="Estimated statutory charges", value=_inr(total) if total is not None else fmt.UNAVAILABLE,
                             note=confidence_text))
    gross, net, _, why_net = realized_totals(report)
    lines.append(CardLineOut(label="Realized profit after estimated charges", value=_inr(net) if net is not None else fmt.UNAVAILABLE,
                             note=why_net or ("Estimated; see rates note." if report.status != "NOT_NEEDED" else "Charges were provided with the trades.")))
    lines.append(_versus("Against same-sector random portfolios", t["summary"]["ALT"]))
    lines.append(_versus("Against Nifty 50 random portfolios", t["summary"]["NIFTY"]))
    disclosures = [*t["luck_limitations"], *t["caveats"], confidence_text]
    if import_warning:
        disclosures.append(import_warning + ".")
    if gap_text:
        disclosures.append(gap_text)
    return CardOut(title="Alterfolio audit", as_of_display=format_date(view.as_of), archetype=archetype, lines=lines,
                   disclosures=[d for d in dict.fromkeys(disclosures) if d], footer=FOOTER)
