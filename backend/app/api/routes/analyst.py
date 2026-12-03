from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.analyst.llm import TemplateLLM
from app.analyst.service import ask
from app.api.analyst_wiring import apply_caveats, quant_tools_with_caveats
from app.api.display import render_fact
from app.api.llm_wiring import build_llm
from app.api.copilot_tools import assemble_tools
from app.api.deps import get_analysis_service, get_charges_config, get_current_user_id, get_import_service, get_fundamental_audit, get_ledger
from app.services.ledger import LedgerService
from app.services.portfolio_analysis import PortfolioAnalysisService
from app.services.tradebook_import import TradebookImportService

router = APIRouter(prefix="/api/analyst")


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # no user_id in the body: the user comes from the auth dependency only
    question: str = Field(max_length=2000)
    as_of: date

    @field_validator("question")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip() or "\x00" in v:
            raise ValueError("question must be non-blank text")
        return v


@router.post("/ask")
def ask_route(
    body: AskIn,
    request: Request,
    user_id: UUID = Depends(get_current_user_id),
    analysis: PortfolioAnalysisService = Depends(get_analysis_service),
    ledger: LedgerService = Depends(get_ledger),
    importer: TradebookImportService = Depends(get_import_service),
    charges_config=Depends(get_charges_config),
    audit_service=Depends(get_fundamental_audit),
):
    analysis.require_sealed(body.as_of)  # rejected even when the question needs no quant tool
    tools, caveats = quant_tools_with_caveats(analysis.analyse)
    tools, notes_for = assemble_tools(tools, ledger=ledger, importer=importer, charges_config=charges_config, question=body.question, fundamentals=request.app.state.fundamentals,
                                   audit_service=audit_service)
    llm = build_llm(request)  # injected test LLM, the in-app selection (consent and key gated), else the environment default
    answer = ask(user_id, body.question, body.as_of, llm=llm, tools=tools, retriever=request.app.state.retriever, render=render_fact)
    # `answer_source` tells the reader whether the words came from the offline template or from a language model.
    notes = caveats() + notes_for(answer.provenance.get("intents", []), user_id, body.as_of)
    return {**apply_caveats(answer, notes).to_dict(), "answer_source": "template" if isinstance(llm, TemplateLLM) else "llm"}
