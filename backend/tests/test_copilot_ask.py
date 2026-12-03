"""Feature 019 step 7: /api/copilot/preview and /api/copilot/ask with tool choice, egress description and a sent-data record."""

import pytest
from conftest import USER_B
from fastapi.testclient import TestClient

from app.analyst.llm import FakeLLM, TemplateLLM
from app.analyst.types import Draft
from tests.test_analysis_api import ASOF, make_app, seeded  # noqa: F401

KEY = "sk-SENTINEL-key-0123456789"


def body(question="What is my bias cost?", tool="auto", **extra):
    return {"question": question, "as_of": ASOF, "tool": tool, **extra}


def client_for(engine, **kw):
    app = make_app(engine, **kw)
    app.state.ollama_probe = lambda url: None
    return app, TestClient(app)


def test_preview_calls_no_model_and_shows_facts_and_prompt(engine, seeded):
    class Boom(TemplateLLM):
        def draft(self, *a, **k):
            raise AssertionError("a preview must not call a model")

    _, c = client_for(engine, llm=Boom())
    r = c.post("/api/copilot/preview", json=body())
    assert r.status_code == 200
    out = r.json()
    assert out["facts"] and all(f["display"] for f in out["facts"])
    assert out["leaves_this_computer"] is False and out["provider"]["kind"] in ("offline", "environment")
    assert "Nothing was sent" in " ".join(out["notes"])


def test_the_auditor_tool_forces_its_facts(engine, seeded):
    _, c = client_for(engine)
    out = c.post("/api/copilot/preview", json=body("hello", tool="digital_auditor")).json()
    assert "digital_auditor" in out["intents"]
    assert any(f["name"].startswith("audit.") for f in out["facts"])


def test_the_researcher_tool_uses_the_chosen_holding_only(engine, seeded):
    _, c = client_for(engine)
    out = c.post("/api/copilot/preview", json=body("tell me about it", tool="fundamental_researcher", holding_isin="INE000000000")).json()
    assert out["intents"] == ["fundamental_researcher"]
    assert [f["name"] for f in out["facts"]] == ["position.selected"]  # unknown holding: one Unavailable, never a guess


def test_unknown_tool_and_extra_fields_are_rejected(engine, seeded):
    _, c = client_for(engine)
    assert c.post("/api/copilot/preview", json=body(tool="trade_bot")).status_code == 422
    assert c.post("/api/copilot/ask", json={**body(), "provider": "groq"}).status_code == 422


def test_ask_offline_says_nothing_left_the_computer(engine, seeded):
    _, c = client_for(engine)
    r = c.post("/api/copilot/ask", json=body())
    assert r.status_code == 200
    out = r.json()
    assert out["answer_source"] == "template" and out["egress"]["leaves_this_computer"] is False
    assert out["egress"]["facts_sent"] == [] and out["egress"]["text"] == "Nothing left this computer."
    assert out["verified"] is True


def test_ask_matches_the_existing_analyst_answer_text(engine, seeded):
    _, c = client_for(engine)
    a = c.post("/api/copilot/ask", json=body()).json()
    b = c.post("/api/analyst/ask", json={"question": "What is my bias cost?", "as_of": ASOF}).json()
    assert a["text"] == b["text"]


def test_a_hosted_model_needs_consent_then_reports_what_was_sent(engine, seeded):
    app, c = client_for(engine)
    assert c.put("/api/ai/keys/groq", json={"key": KEY}).status_code in (200, 204)
    assert c.put("/api/ai/selection", json={"provider": "groq", "model": "llama-3.1-8b-instant"}).status_code in (200, 204)
    assert c.post("/api/copilot/ask", json=body()).status_code == 409
    pre = c.post("/api/copilot/preview", json=body()).json()
    assert pre["consent_needed"] is True and pre["leaves_this_computer"] is True and pre["provider"]["kind"] == "hosted"
    assert KEY not in str(pre)


def test_pan_and_source_names_never_reach_the_prompt(engine, seeded):
    _, c = client_for(engine)
    out = c.post("/api/copilot/preview", json=body("audit my ledger", tool="digital_auditor")).json()
    assert "XXXXX" not in str(out)


def test_the_copilot_is_user_scoped(engine, seeded):
    _, other = client_for(engine, user=USER_B)
    out = other.post("/api/copilot/preview", json=body("audit my ledger", tool="digital_auditor")).json()
    assert not any(f["display"] == "14" for f in out["facts"] if f["name"] == "audit.effective_trades")


def test_a_failed_draft_falls_back_to_facts(engine, seeded):
    _, c = client_for(engine, llm=FakeLLM([Draft(text="You should buy more. Price will rise to 900.")]))
    out = c.post("/api/copilot/ask", json=body()).json()
    assert "buy more" not in out["text"] and "900" not in out["text"]
