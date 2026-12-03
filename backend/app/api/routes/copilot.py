from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.analyst import harness
from app.analyst.advice_guard import prediction_errors
from app.analyst.egress import egress_violations
from app.analyst.harness import draft_prompt, select_passages
from app.analyst.llm import fact_line
from app.analyst.numbers import check
from app.analyst.semantics import semantic_errors
from app.analyst.types import Draft
from app.analyst.llm import TemplateLLM
from app.analyst.service import ask
from app.api.analyst_wiring import apply_caveats, quant_tools_with_caveats
from app.api.copilot_engine import CaptureLLM, RecordingLLM, TOOL_ROUTES, describe_provider
from app.api.copilot_tools import assemble_tools, describe_passage
from app.api.deps import (get_analysis_service, get_charges_config, get_current_user_id, get_fundamental_audit, get_import_service,
                          get_ledger)
from app.api.display import render_fact
from app.api.llm_wiring import build_llm
from app.api.pack_store import TTL, PackStore, Snapshot
from app.domain.display import format_date, format_inr, format_plain, format_price
from app.schemas.copilot import (BreakdownIn, BreakdownOut, CellOut, CopilotAnswerOut, CopilotAskIn, DocumentOut, EgressOut, FactOut,
                                 PackOut, PackVerifyIn, PackVerifyOut, CitationOut, PreviewOut, ProviderInfoOut, TotalOut)
from app.schemas.trade import money_str
from app.services.breakdown import Breakdown, Cell, build_breakdown
from app.services.errors import BatchNotFoundError
from app.services.ledger import LedgerService
from app.services.portfolio_analysis import PortfolioAnalysisService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/api/copilot")

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _cell(c: Cell) -> CellOut:
    """Server formatting of one cell; an unavailable value says so. The frontend shows `display` and formats nothing."""
    if c.value is None:
        return CellOut(value=None, display="Unavailable")
    if c.kind == "date":
        return CellOut(value=c.value.isoformat(), display=format_date(c.value))
    if c.kind == "month":
        return CellOut(value=c.value.isoformat(), display=f"{_MONTHS[c.value.month - 1]} {c.value.year}")
    if c.kind == "count":
        return CellOut(value=str(int(c.value)), display=format_plain(c.value))
    if c.kind in ("qty", "price", "inr"):  # quantized once, here, like every other API amount (6 decimals)
        shown = {"qty": format_plain, "price": format_price, "inr": format_inr}[c.kind](c.value)
        return CellOut(value=money_str(c.value), display=shown)
    return CellOut(value=str(c.value), display=str(c.value))


def present_breakdown(b: Breakdown) -> BreakdownOut:
    return BreakdownOut(kind=b.kind, title=b.title, columns=list(b.columns), rows=[[_cell(c) for c in row] for row in b.rows],
                        totals=[TotalOut(label=label, **_cell(c).model_dump()) for label, c in b.totals], notes=list(b.notes))


@router.post("/breakdown", response_model=BreakdownOut)
def breakdown(
    body: BreakdownIn,
    user_id: UUID = Depends(get_current_user_id),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
):
    """Exact Decimal breakdowns from typed parameters. No model is involved; user-scoped; `as_of` cuts by trade time."""
    note = None
    if body.kind == "batch" and body.batch_id is not None:  # a missing id is the service's 422, not a 404
        found = next((s.batch for s in importer.status(user_id=user_id).batches if s.batch.id == body.batch_id), None)
        if found is None:
            raise BatchNotFoundError()
        span = "" if found.covered_from is None else f"; it covers {format_date(found.covered_from)} to {format_date(found.covered_to)}"
        note = (f"Upload {found.file_name}: {found.imported} rows imported, {found.duplicates} already imported, "
                f"{found.rejected_total} rejected{span}.")
    result = build_breakdown(ledger.entries(user_id=user_id), body.kind, config=config, corporate_actions=ledger.corporate_actions,
                             isin=body.isin, start=body.from_date, end=body.to_date, batch_id=body.batch_id, as_of=body.as_of,
                             batch_note=note)
    return present_breakdown(result)


# ---- ask and preview --------------------------------------------------------------------------------------------------------

def _tools(body: CopilotAskIn, analysis, ledger, importer, config, fundamentals=None, audit_service=None):
    analysis.require_sealed(body.as_of)  # rejected even when the question needs no quant tool
    base, caveats = quant_tools_with_caveats(analysis.analyse)
    tools, notes_for = assemble_tools(base, ledger=ledger, importer=importer, charges_config=config, question=body.question,
                                      holding_isin=body.holding_isin, fundamentals=fundamentals, audit_service=audit_service)
    return tools, caveats, notes_for


def _documents(passages) -> list[DocumentOut]:
    return [DocumentOut(**describe_passage(p.chunk_id, p.source_id, p.published_at)) for p in passages]


@router.post("/preview", response_model=PreviewOut)
def preview(
    body: CopilotAskIn,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    analysis: PortfolioAnalysisService = Depends(get_analysis_service),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
    audit_service=Depends(get_fundamental_audit),
):
    """What would be sent, exactly, without calling any model: the facts, the passages and the prompt text the model would receive."""
    tools, _, _ = _tools(body, analysis, ledger, importer, config, request.app.state.fundamentals, audit_service)
    capture = CaptureLLM()
    answer = ask(user_id, body.question, body.as_of, llm=capture, tools=tools, retriever=request.app.state.retriever,
                 render=render_fact, forced=TOOL_ROUTES[body.tool])
    provider = describe_provider(request)
    shown = select_passages(capture.passages)
    prompt = draft_prompt(body.question, capture.facts, shown, ()) if (capture.facts or capture.passages) else ""
    notes = ["Nothing was sent: this is a preview.", "Your question is part of the prompt. A model also receives fixed instructions."]
    if provider.kind == "hosted":
        notes.append("This provider is hosted: a real question sends the facts and passages above to it, after your consent.")
    return PreviewOut(
        tool=body.tool, intents=list(answer.provenance.get("intents", [])),
        provider=ProviderInfoOut(kind=provider.kind, provider=provider.provider, label=provider.label, model=provider.model),
        consent_needed=provider.consent_needed, leaves_this_computer=provider.kind == "hosted",
        facts=[FactOut(name=f.name, display=render_fact(f), unit=f.unit) for f in capture.facts],
        documents=_documents(p for p, _ in shown), prompt=prompt, notes=notes)


@router.post("/ask", response_model=CopilotAnswerOut)
def copilot_ask(
    body: CopilotAskIn,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    analysis: PortfolioAnalysisService = Depends(get_analysis_service),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
    audit_service=Depends(get_fundamental_audit),
):
    """Answer with the chosen tool. Same guards as every answer (numbers, meaning, advice); the response also says what was sent."""
    tools, caveats, notes_for = _tools(body, analysis, ledger, importer, config, request.app.state.fundamentals, audit_service)
    inner = build_llm(request)  # 409 consent_required / 503 not configured are raised here, before any model exists
    provider = describe_provider(request, inner)
    recorder = RecordingLLM(inner, guard_egress=provider.kind == "hosted")
    answer = ask(user_id, body.question, body.as_of, llm=recorder, tools=tools, retriever=request.app.state.retriever,
                 render=render_fact, forced=TOOL_ROUTES[body.tool])
    intents = list(answer.provenance.get("intents", []))
    answer = apply_caveats(answer, caveats() + notes_for(intents, user_id, body.as_of))
    cited = {c.ref for c in answer.citations if c.kind == "chunk"}
    hosted = provider.kind == "hosted"
    sent = bool(recorder.facts or recorder.passages)
    return CopilotAnswerOut(
        **{k: v for k, v in answer.to_dict().items() if k in ("text", "citations", "verified", "as_of", "attempts", "provenance")},
        answer_source="template" if isinstance(inner, TemplateLLM) else "llm", tool=body.tool, intents=intents,
        sources=_documents(p for p in recorder.passages if p.chunk_id in cited),
        egress=EgressOut(
            provider=ProviderInfoOut(kind=provider.kind, provider=provider.provider, label=provider.label, model=provider.model),
            leaves_this_computer=hosted and sent, facts_sent=[f.name for f in recorder.facts] if hosted else [],
            documents_sent=[p.chunk_id for p in recorder.passages] if hosted else [],
            text=("Facts and passages were sent to " + provider.label + ".") if hosted and sent else "Nothing left this computer."))


# ---- prompt pack: use your own subscription, the numbers stay locked ---------------------------------------------------------

_PACK_STEPS = [
    "Copy the prompt and paste it into the chat you already pay for.",
    "Paste the model's reply back here and press Verify.",
    "Only a reply whose numbers all come from the placeholders is shown; anything else is replaced by the raw facts.",
]


@router.post("/pack", response_model=PackOut)
def make_pack(
    body: CopilotAskIn,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    analysis: PortfolioAnalysisService = Depends(get_analysis_service),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    config=Depends(get_charges_config),
    audit_service=Depends(get_fundamental_audit),
):
    """A number-locked prompt for a chat outside this app. Holds only the tool's facts and passages; the server keeps what it showed."""
    tools, _, _ = _tools(body, analysis, ledger, importer, config, request.app.state.fundamentals, audit_service)
    capture = CaptureLLM()
    answer = ask(user_id, body.question, body.as_of, llm=capture, tools=tools, retriever=request.app.state.retriever,
                 render=render_fact, forced=TOOL_ROUTES[body.tool])
    shown = select_passages(capture.passages)
    prompt = harness.pack_prompt(body.question, capture.facts, shown, render_fact)
    if egress_violations(prompt):  # structural guard: no tool emits these, so this is belt and braces
        raise HTTPException(status_code=422, detail={"code": "egress_blocked", "message": "the prompt held data that must not leave this computer"})
    intents = tuple(answer.provenance.get("intents", []))
    store: PackStore = request.app.state.packs
    now = request.app.state.clock()
    pack_id = store.put(Snapshot(user_id, now, body.as_of, tuple(capture.facts), tuple(p for p, _ in shown), intents), now)
    return PackOut(pack_id=pack_id, expires_in_minutes=int(TTL.total_seconds() // 60), tool=body.tool, intents=list(intents),
                   facts=[FactOut(name=f.name, display=render_fact(f), unit=f.unit) for f in capture.facts],
                   documents=_documents(p for p, _ in shown), prompt=prompt, instructions=_PACK_STEPS)


@router.post("/pack/verify", response_model=PackVerifyOut)
def verify_pack(body: PackVerifyIn, request: Request, user_id: UUID = Depends(get_current_user_id)):
    """Fill the placeholders and run the same checks as every answer. No model and no network. A failure shows the raw facts."""
    snap = request.app.state.packs.get(body.pack_id, user_id, request.app.state.clock())
    if snap is None:
        raise HTTPException(status_code=404, detail={"code": "pack_not_found", "message": "this prompt pack is unknown or has expired; make a new one"})
    text = body.answer_text
    if not text.strip() or len(text) > 4000:
        raise HTTPException(status_code=422, detail={"code": "invalid_answer_text", "message": "paste a reply of 1 to 4000 characters"})
    raw = text
    draft, errors = harness.fill(Draft(text), snap.facts, snap.passages, render_fact)
    errors += check(draft, snap.facts, snap.passages, snap.as_of, render_fact)
    errors += semantic_errors(raw, draft.text, snap.facts)
    errors += harness.style_errors(draft.text)
    errors += prediction_errors(draft.text)
    errors = list(dict.fromkeys(errors))
    if errors:
        facts_text = "\n".join(fact_line(f, render_fact) for f in snap.facts) or "No verified facts are available for this question."
        return PackVerifyOut(verified=False, text=facts_text, problems=[e[:harness.BULLET_CHARS] for e in errors[:harness.MAX_BULLETS]],
                             citations=[CitationOut(kind="tool", ref=s) for s in dict.fromkeys(f.source for f in snap.facts)])
    cites = [CitationOut(kind="tool", ref=s) for s in dict.fromkeys(f.source for f in snap.facts)]
    used = {c.source for c in draft.claims}
    cites += [CitationOut(kind="chunk", ref=p.chunk_id) for p in snap.passages if p.chunk_id in used or p.chunk_id in draft.text]
    return PackVerifyOut(verified=True, text=draft.text, problems=[], citations=cites)
