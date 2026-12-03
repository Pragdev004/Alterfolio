import os

from fastapi import APIRouter, HTTPException, Request

from app.analyst.llm_openai import list_ollama_models
from app.analyst.runtime_settings import BY_ID, PROVIDERS, ollama_url
from app.analyst.settings import ai_env
from app.schemas.ai_settings import ConsentIn, KeyIn, ProviderOut, ProvidersOut, SelectionIn, SelectionOut

router = APIRouter(prefix="/api/ai")

EGRESS_TEXT = ("A hosted model receives only the facts and document passages for your question: never a PAN, account or source name, "
               "typed balance or raw trade row. A model on this computer (Ollama) sends nothing off it.")
_NOTES = {
    "ollama": "Runs on this computer. Models are detected automatically.",
    "groq": "Hosted. Needs an API key and your consent.",
    "gemini": "Hosted, reached through Google's OpenAI-compatible endpoint. Needs an API key and your consent.",
    "claude": "Hosted, reached through Anthropic's OpenAI-compatible endpoint (a compatibility layer). Needs an API key and your consent.",
    "openai": "Hosted. Needs an API key and your consent.",
}


def _probe(request: Request):
    """Ollama detection; replaceable on `app.state.ollama_probe` (tests inject a fake: no network)."""
    return request.app.state.ollama_probe


def _runtime(request: Request):
    return request.app.state.runtime_ai


def _provider_or_404(provider: str):
    spec = BY_ID.get(provider)
    if spec is None:
        raise HTTPException(status_code=404, detail={"code": "unknown_provider", "message": "unknown provider"})
    return spec


def _snapshot(request: Request) -> ProvidersOut:
    runtime, env = _runtime(request), ai_env()
    selected = runtime.selection
    out = []
    for p in PROVIDERS:
        models = _probe(request)(ollama_url(env)) if p.local else None
        out.append(ProviderOut(
            id=p.id, label=p.label, local=p.local, configured=runtime.configured(p.id, env), key_source=runtime.key_source(p.id, env),
            needs_consent=not runtime.has_consent(p.id), consent=runtime.has_consent(p.id),
            reachable=None if not p.local else models is not None, models=[] if not p.local else (models or []), note=_NOTES[p.id]))
    return ProvidersOut(selected=None if selected is None else SelectionOut(provider=selected[0], model=selected[1]),
                        default_is_offline=selected is None and os.environ.get("AI_PROVIDER", "none") == "none",
                        providers=out, egress_text=EGRESS_TEXT)


@router.get("/providers", response_model=ProvidersOut)
def providers(request: Request):
    return _snapshot(request)


@router.put("/selection", response_model=ProvidersOut)
def select(body: SelectionIn, request: Request):
    _provider_or_404(body.provider)
    try:
        _runtime(request).set_selection(body.provider, body.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_ai_setting", "message": str(exc)}) from exc
    return _snapshot(request)


@router.delete("/selection", response_model=ProvidersOut)
def clear_selection(request: Request):
    _runtime(request).clear_selection()
    return _snapshot(request)


@router.put("/keys/{provider}", response_model=ProvidersOut)
def put_key(provider: str, body: KeyIn, request: Request):
    _provider_or_404(provider)
    try:
        _runtime(request).set_key(provider, body.key.get_secret_value())
    except ValueError as exc:  # the message is fixed text and never holds what was typed
        raise HTTPException(status_code=422, detail={"code": "invalid_ai_setting", "message": str(exc)}) from exc
    _clear_clients()
    return _snapshot(request)


@router.delete("/keys/{provider}", response_model=ProvidersOut)
def delete_key(provider: str, request: Request):
    _provider_or_404(provider)
    _runtime(request).clear_key(provider)
    _clear_clients()
    return _snapshot(request)


@router.post("/consent", response_model=ProvidersOut)
def consent(body: ConsentIn, request: Request):
    _provider_or_404(body.provider)
    try:
        _runtime(request).set_consent(body.provider, body.agreed)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_ai_setting", "message": str(exc)}) from exc
    return _snapshot(request)


def _clear_clients() -> None:
    """Drop cached chat clients so a removed or replaced key is not kept alive in a connection pool."""
    try:
        from app.analyst.llm_langchain import clear_model_cache
        clear_model_cache()
    except ImportError:
        pass
