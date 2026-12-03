"""Feature 019 step 6: runtime AI settings and the model picker API. Keys live in memory only and never leak."""

import inspect
import logging

import pytest
from fastapi.testclient import TestClient

import app.analyst.runtime_settings as runtime_module
from app.analyst.llm import TemplateLLM
from app.analyst.runtime_settings import ConsentRequired, ProviderNotConfigured, RuntimeAISettings, Secret, ollama_url
from app.api.display import render_fact
from tests.test_analysis_api import ASOF, make_app, seeded  # noqa: F401  (fixtures and helpers)

KEY = "sk-SENTINEL-key-0123456789"
GENERIC = "generic-SENTINEL-key-9876543210"
Q = {"question": "What is my bias cost?", "as_of": ASOF}


# ---- the settings object -----------------------------------------------------------------------------------------------------

def test_a_secret_never_shows_its_value():
    s = Secret(KEY)
    assert KEY not in repr(s) and KEY not in str(s) and s.reveal() == KEY


def test_the_settings_repr_lists_names_never_keys():
    rt = RuntimeAISettings()
    rt.set_key("groq", KEY)
    rt.set_selection("groq", "llama-3.1-8b-instant")
    assert KEY not in repr(rt) and "groq" in repr(rt)


def test_the_module_has_no_way_to_write_a_key_to_disk():
    source = inspect.getsource(runtime_module)
    assert "open(" not in source and "write_text" not in source and "write_bytes" not in source and "pickle" not in source


@pytest.mark.parametrize("provider, model", [("nope", "m"), ("groq", ""), ("groq", "has space"), ("groq", "x" * 121), ("groq", "-lead")])
def test_a_bad_selection_is_refused(provider, model):
    with pytest.raises(ValueError):
        RuntimeAISettings().set_selection(provider, model)


@pytest.mark.parametrize("provider, key", [("ollama", KEY), ("nope", KEY), ("groq", "short"), ("groq", "has space inside key"), ("groq", "x" * 513)])
def test_a_bad_key_is_refused_without_echoing_it(provider, key):
    with pytest.raises(ValueError) as err:
        RuntimeAISettings().set_key(provider, key)
    assert key not in str(err.value) or key == "short"


def test_a_hosted_provider_needs_consent_before_anything_is_built():
    rt = RuntimeAISettings()
    rt.set_selection("groq", "m")
    rt.set_key("groq", KEY)
    with pytest.raises(ConsentRequired):
        rt.resolved_env({})
    rt.set_consent("groq", True)
    assert rt.resolved_env({})["AI_API_KEY"] == KEY
    rt.set_consent("groq", False)
    with pytest.raises(ConsentRequired):
        rt.resolved_env({})


def test_ollama_needs_neither_key_nor_consent_and_uses_the_local_endpoint():
    rt = RuntimeAISettings()
    rt.set_selection("ollama", "llama3.2:3b")
    env = rt.resolved_env({})
    assert env["AI_MODEL"] == "openai:llama3.2:3b" and env["AI_BASE_URL"] == "http://localhost:11434/v1" and env["AI_API_KEY"] == "ollama"
    assert rt.resolved_env({"AI_OLLAMA_URL": "http://box:1234/"})["AI_BASE_URL"] == "http://box:1234/v1"
    with pytest.raises(ValueError):
        rt.set_consent("ollama", True)


def test_a_missing_key_is_not_configured_and_names_the_provider_not_the_key():
    rt = RuntimeAISettings()
    rt.set_selection("claude", "m")
    rt.set_consent("claude", True)
    with pytest.raises(ProviderNotConfigured, match="Anthropic Claude"):
        rt.resolved_env({})


def test_the_generic_ai_api_key_is_never_sent_to_a_selected_provider():
    rt = RuntimeAISettings()
    rt.set_selection("claude", "m")
    rt.set_consent("claude", True)
    base = {"AI_API_KEY": GENERIC, "GROQ_API_KEY": "groq-SENTINEL-key-111222333", "AI_BASE_URL": "http://elsewhere/v1"}
    with pytest.raises(ProviderNotConfigured):  # only Anthropic's own variable, or a typed key, may be used
        rt.resolved_env(base)
    rt.set_selection("groq", "m")
    rt.set_consent("groq", True)
    env = rt.resolved_env(base)
    assert env["AI_API_KEY"] == "groq-SENTINEL-key-111222333" and "AI_BASE_URL" not in env  # its own key; a stray base URL is dropped
    assert GENERIC not in env.values()


def test_a_typed_key_wins_over_the_environment_and_endpoints_are_fixed_per_provider():
    rt = RuntimeAISettings()
    rt.set_key("gemini", KEY)
    rt.set_selection("gemini", "m")
    rt.set_consent("gemini", True)
    env = rt.resolved_env({"GOOGLE_API_KEY": "from-environment-0123456789"})
    assert env["AI_API_KEY"] == KEY and env["AI_BASE_URL"].startswith("https://generativelanguage.googleapis.com/")
    assert env["AI_MODEL"] == "openai:m" and env["AI_PROVIDER"] == "langchain"


def test_ollama_url_comes_from_the_environment_only():
    assert ollama_url({}) == "http://localhost:11434" and ollama_url({"AI_OLLAMA_URL": "http://h:1/"}) == "http://h:1"


# ---- the API -----------------------------------------------------------------------------------------------------------------

@pytest.fixture
def api(engine, seeded):
    app = make_app(engine)
    app.state.ollama_probe = lambda url: ["llama3.2:3b", "qwen2.5:7b"]
    return app, TestClient(app)


def ids(resp):
    return {p["id"]: p for p in resp.json()["providers"]}


def test_providers_lists_five_with_ollama_models_detected(api):
    _, client = api
    body = client.get("/api/ai/providers").json()
    assert body["selected"] is None and body["default_is_offline"] is True and "never a PAN" in body["egress_text"]
    p = ids(client.get("/api/ai/providers"))
    assert set(p) == {"ollama", "groq", "gemini", "claude", "openai"}
    assert p["ollama"]["reachable"] is True and p["ollama"]["models"] == ["llama3.2:3b", "qwen2.5:7b"]
    assert p["ollama"]["local"] is True and p["ollama"]["needs_consent"] is False and p["ollama"]["configured"] is True
    assert p["groq"]["configured"] is False and p["groq"]["needs_consent"] is True and p["groq"]["reachable"] is None


def test_an_unreachable_ollama_says_so_with_no_models(api):
    app, client = api
    app.state.ollama_probe = lambda url: None
    p = ids(client.get("/api/ai/providers"))["ollama"]
    assert p["reachable"] is False and p["models"] == []


def test_a_key_is_held_never_returned_and_can_be_forgotten(api, caplog):
    caplog.set_level(logging.DEBUG)
    app, client = api
    put = client.put("/api/ai/keys/groq", json={"key": KEY})
    assert put.status_code == 200 and ids(put)["groq"]["configured"] is True and ids(put)["groq"]["key_source"] == "app"
    assert KEY not in put.text and KEY not in client.get("/api/ai/providers").text
    gone = client.delete("/api/ai/keys/groq")
    assert ids(gone)["groq"]["configured"] is False and KEY not in gone.text
    assert KEY not in caplog.text and KEY not in repr(app.state.runtime_ai)


def test_a_bad_key_is_422_and_the_response_does_not_echo_it(api, caplog):
    caplog.set_level(logging.DEBUG)
    _, client = api
    typed = "has space inside the key"
    resp = client.put("/api/ai/keys/groq", json={"key": typed})
    assert resp.status_code == 422 and resp.json()["detail"]["code"] == "invalid_ai_setting"
    assert typed not in resp.text and typed not in caplog.text


def test_unknown_providers_and_bad_models_are_refused(api):
    _, client = api
    assert client.put("/api/ai/keys/nope", json={"key": KEY}).status_code == 404
    assert client.put("/api/ai/selection", json={"provider": "nope", "model": "m"}).status_code == 404
    assert client.put("/api/ai/selection", json={"provider": "groq", "model": "bad model"}).status_code == 422
    assert client.post("/api/ai/consent", json={"provider": "ollama", "agreed": True}).status_code == 422


def test_selecting_and_consenting_show_in_the_snapshot(api):
    _, client = api
    sel = client.put("/api/ai/selection", json={"provider": "groq", "model": "llama-3.1-8b-instant"})
    assert sel.json()["selected"] == {"provider": "groq", "model": "llama-3.1-8b-instant"} and sel.json()["default_is_offline"] is False
    assert ids(client.post("/api/ai/consent", json={"provider": "groq", "agreed": True}))["groq"]["consent"] is True
    assert client.delete("/api/ai/selection").json()["selected"] is None


class Echo:
    """A model double that answers with the offline template's own draft, so the real checks still run."""

    fallback_to_template = False

    def draft(self, question, facts, passages, errors):
        return TemplateLLM(render=render_fact).draft(question, facts, passages, errors)


@pytest.fixture
def captured(monkeypatch):
    seen = {}

    def fake(cls, env=None, **kw):
        seen["env"] = dict(env)
        return Echo()
    monkeypatch.setattr("app.analyst.llm_langchain.LangChainLLM.from_env", classmethod(fake))
    return seen


def test_a_hosted_selection_without_consent_is_409_before_any_model_is_built(api, captured):
    _, client = api
    client.put("/api/ai/keys/groq", json={"key": KEY})
    client.put("/api/ai/selection", json={"provider": "groq", "model": "m"})
    resp = client.post("/api/analyst/ask", json=Q)
    assert resp.status_code == 409 and resp.json()["detail"]["code"] == "consent_required" and not captured


def test_consent_without_a_key_is_503_not_configured_and_names_no_key(api, captured):
    _, client = api
    client.put("/api/ai/selection", json={"provider": "claude", "model": "m"})
    client.post("/api/ai/consent", json={"provider": "claude", "agreed": True})
    resp = client.post("/api/analyst/ask", json=Q)
    assert resp.status_code == 503 and resp.json()["detail"]["code"] == "ai_provider_not_configured" and not captured


def test_with_key_and_consent_the_model_gets_that_providers_key_and_the_answer_is_still_checked(api, captured, caplog):
    caplog.set_level(logging.DEBUG)
    _, client = api
    client.put("/api/ai/keys/groq", json={"key": KEY})
    client.put("/api/ai/selection", json={"provider": "groq", "model": "llama-3.1-8b-instant"})
    client.post("/api/ai/consent", json={"provider": "groq", "agreed": True})
    resp = client.post("/api/analyst/ask", json=Q)
    assert resp.status_code == 200 and resp.json()["answer_source"] == "llm" and resp.json()["verified"] is True
    assert captured["env"]["AI_MODEL"] == "groq:llama-3.1-8b-instant" and captured["env"]["AI_API_KEY"] == KEY
    assert KEY not in resp.text and KEY not in caplog.text


def test_a_local_model_needs_no_consent(api, captured):
    _, client = api
    client.put("/api/ai/selection", json={"provider": "ollama", "model": "llama3.2:3b"})
    resp = client.post("/api/analyst/ask", json=Q)
    assert resp.status_code == 200 and captured["env"]["AI_BASE_URL"].endswith("/v1")


def test_clearing_the_selection_returns_to_the_offline_template(api, captured):
    _, client = api
    client.put("/api/ai/selection", json={"provider": "ollama", "model": "m"})
    client.delete("/api/ai/selection")
    assert client.post("/api/analyst/ask", json=Q).json()["answer_source"] == "template"


def test_an_injected_model_still_wins_for_tests(engine, seeded):
    app = make_app(engine, llm=Echo())
    app.state.ollama_probe = lambda url: None  # tests never touch the network
    client = TestClient(app)
    client.put("/api/ai/selection", json={"provider": "groq", "model": "m"})  # would be 409 without consent
    assert client.post("/api/analyst/ask", json=Q).status_code == 200


def test_a_restart_forgets_keys_selection_and_consent(engine, seeded):
    first = make_app(engine)
    first.state.ollama_probe = lambda url: None
    c1 = TestClient(first)
    c1.put("/api/ai/keys/groq", json={"key": KEY})
    c1.post("/api/ai/consent", json={"provider": "groq", "agreed": True})
    c1.put("/api/ai/selection", json={"provider": "groq", "model": "m"})
    second = make_app(engine)  # a new process in effect
    second.state.ollama_probe = lambda url: None
    c2 = TestClient(second)
    body = c2.get("/api/ai/providers").json()
    p = {x["id"]: x for x in body["providers"]}
    assert body["selected"] is None and p["groq"]["configured"] is False and p["groq"]["consent"] is False


def test_an_unknown_field_is_refused_so_a_key_cannot_ride_in_a_surprise_field(api):
    _, client = api
    assert client.put("/api/ai/keys/groq", json={"key": KEY, "provider": "claude"}).status_code == 422


# ---- Ollama detection (no network: an httpx mock transport) ------------------------------------------------------------------

def _client(handler):
    import httpx
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_detection_returns_sorted_unique_model_names():
    import httpx
    from app.analyst.llm_openai import list_ollama_models
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}, {"name": "llama3.2:3b"}, {"name": "llama3.2:3b"}, {"nope": 1}]})
    assert list_ollama_models("http://localhost:11434/", client=_client(handler)) == ["llama3.2:3b", "qwen2.5:7b"]
    assert seen == ["http://localhost:11434/api/tags"]


@pytest.mark.parametrize("handler_status, payload", [(500, {}), (200, "not json"), (200, {"models": "x"}), (404, {})])
def test_detection_never_raises_and_says_none_when_it_cannot_tell(handler_status, payload):
    import httpx
    from app.analyst.llm_openai import list_ollama_models

    def handler(request):
        return httpx.Response(handler_status, json=payload) if not isinstance(payload, str) else httpx.Response(handler_status, text=payload)
    assert list_ollama_models("http://x", client=_client(handler)) is None


def test_a_refused_connection_is_none_not_an_error():
    import httpx
    from app.analyst.llm_openai import list_ollama_models

    def handler(request):
        raise httpx.ConnectError("refused")
    assert list_ollama_models("http://x", client=_client(handler)) is None
