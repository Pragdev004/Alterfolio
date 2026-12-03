"""Feature 019 step 8: the prompt-pack bridge. A pasted answer is accepted only if every number comes from a placeholder."""

from datetime import timedelta

from conftest import USER_B
from fastapi.testclient import TestClient

from app.api.pack_store import MAX_PER_USER, TTL, PackStore, Snapshot
from tests.test_analysis_api import ASOF, NOW, make_app, seeded  # noqa: F401


def client_for(engine, user=None):
    app = make_app(engine, **({"user": user} if user else {}))
    return app, TestClient(app)


def pack(c, question="What is my bias cost?", tool="auto", **extra):
    r = c.post("/api/copilot/pack", json={"question": question, "as_of": ASOF, "tool": tool, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def verify(c, pack_id, text):
    return c.post("/api/copilot/pack/verify", json={"pack_id": pack_id, "answer_text": text})


def first_name(p):
    return p["facts"][0]["name"]


def test_the_pack_holds_rules_question_and_facts_and_nothing_else(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    assert "{fact:NAME}" in p["prompt"] and "QUESTION:" in p["prompt"] and "FACTS:" in p["prompt"]
    assert p["pack_id"] and p["facts"] and "XXXXX" not in str(p)
    assert len(p["instructions"]) == 3


def test_placeholders_are_filled_and_verified(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    name = next(f["name"] for f in p["facts"] if f["display"] != "Unavailable")
    shown = next(f["display"] for f in p["facts"] if f["name"] == name)
    out = verify(c, p["pack_id"], f"The results show {{fact:{name}}} for this item.").json()
    assert out["verified"] is True and shown in out["text"] and out["problems"] == []


def test_a_typed_digit_is_rejected_and_the_raw_facts_are_shown(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    out = verify(c, p["pack_id"], "The cost was 12345 rupees.").json()
    assert out["verified"] is False and "12345" not in out["text"]
    assert out["problems"] and all(f["name"] in out["text"] for f in p["facts"][:1])


def test_a_forged_placeholder_name_is_rejected(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    out = verify(c, p["pack_id"], "It is {fact:made.up.name} in total.").json()
    assert out["verified"] is False


def test_advice_and_predictions_are_blocked(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    name = first_name(p)
    for text in (f"You should buy more; cost {{fact:{name}}}.", f"The price will rise after {{fact:{name}}}."):
        assert verify(c, p["pack_id"], text).json()["verified"] is False


def test_another_user_cannot_use_a_pack(engine, seeded):
    _, a = client_for(engine)
    _, b = client_for(engine, user=USER_B)
    p = pack(a)
    r = verify(b, p["pack_id"], "Anything.")
    assert r.status_code == 404 and r.json()["detail"]["code"] == "pack_not_found"
    assert verify(a, "no-such-pack", "x").status_code == 404


def test_a_pack_expires(engine, seeded):
    app, c = client_for(engine)
    p = pack(c)
    later = NOW + TTL + timedelta(seconds=1)
    app.state.clock = lambda: later
    assert verify(c, p["pack_id"], "Anything.").status_code == 404


def test_the_store_caps_packs_per_user():
    from uuid import uuid4
    store, user, ids = PackStore(), uuid4(), []
    for i in range(MAX_PER_USER + 5):
        ids.append(store.put(Snapshot(user, NOW + timedelta(seconds=i), ASOF, (), (), ()), NOW + timedelta(seconds=i)))
    now = NOW + timedelta(minutes=1)
    assert store.get(ids[0], user, now) is None and store.get(ids[-1], user, now) is not None


def test_empty_or_oversized_answers_are_refused(engine, seeded):
    _, c = client_for(engine)
    p = pack(c)
    assert verify(c, p["pack_id"], "   ").status_code == 422
    assert verify(c, p["pack_id"], "a" * 4001).status_code == 422


def test_the_auditor_pack_works_and_holds_no_pan(engine, seeded):
    _, c = client_for(engine)
    p = pack(c, "check my ledger", tool="digital_auditor")
    assert any(f["name"].startswith("audit.") for f in p["facts"]) and "XXXXX" not in p["prompt"]
