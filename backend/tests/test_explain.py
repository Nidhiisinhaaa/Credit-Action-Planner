"""'Explain simply' tests. These never call a real LLM: a guard fails any attempt."""
import copy
import re
from datetime import date

import pytest
from rest_framework.test import APIClient

from planner import explain as ex
from planner.profiles import build_profiles

DEMO_DAY = date(2027, 1, 7)


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Block the real API in every test and start with an empty cache."""
    def boom(*args, **kwargs):
        raise AssertionError("tests must never call the real LLM API")
    monkeypatch.setattr(ex, "call_claude", boom)
    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", boom)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    ex._cache.clear()


@pytest.fixture
def client():
    return APIClient()


def plan_for(client, pid="missed_emi"):
    body = copy.deepcopy(next(p for p in build_profiles(DEMO_DAY) if p["id"] == pid)["input"])
    body["today"] = DEMO_DAY.isoformat()
    return client.post("/api/plan", body, format="json").json()


def post_explain(client, plan, language="en"):
    return client.post("/api/explain", {"plan": plan, "language": language}, format="json")


def fake_llm(summary="Simple words.", texts=None):
    def call(payload, language, api_key):
        ranks = [a["rank"] for a in payload["actions"]]
        return {"summary": summary,
                "steps": [{"rank": r, "text": (texts or {}).get(r, f"Plain step text.")} for r in ranks]}
    return call


# ---------------------------------------------------------------- no key -> template

@pytest.mark.parametrize("language", ["en", "hi"])
def test_no_key_uses_template(client, language):
    plan = plan_for(client)
    res = post_explain(client, plan, language)
    assert res.status_code == 200
    data = res.json()
    assert data["source"] == "template" and data["language"] == language
    assert [s["rank"] for s in data["steps"]] == [a["rank"] for a in plan["actions"]]
    assert all(s["text"] for s in data["steps"]) and data["summary"] and data["note"]


def test_hindi_template_is_devanagari(client):
    data = post_explain(client, plan_for(client), "hi").json()
    assert re.search(r"[\u0900-\u097F]", data["summary"])
    assert all(re.search(r"[\u0900-\u097F]", s["text"]) for s in data["steps"])


def test_template_mentions_shortfall(client):
    body = copy.deepcopy(next(p for p in build_profiles(DEMO_DAY) if p["id"] == "missed_emi")["input"])
    body.update(today=DEMO_DAY.isoformat(), cash_available="5000")
    plan = client.post("/api/plan", body, format="json").json()
    assert "short" in post_explain(client, plan).json()["summary"]


def test_templates_have_no_numbers(client):
    for pid in ("maxed_out", "missed_emi", "too_many_applications"):
        for lang in ("en", "hi"):
            data = post_explain(client, plan_for(client, pid), lang).json()
            assert not re.search(r"[0-9०-९₹]", data["summary"] + "".join(s["text"] for s in data["steps"]))


# ---------------------------------------------------------------- with a key (mocked LLM)

def test_ai_text_used_when_valid(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    plan = {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay ₹100 EMI"},
                        {"rank": 2, "type": "use_leftover", "title": "₹50 left over"}],
            "shortfall": "0.00", "notes": []}
    out = ex.explain(plan, "en", llm=fake_llm("Do these in order.", {1: "Pay the EMI on time."}))
    assert out["source"] == "ai"
    assert out["summary"] == "Do these in order."
    assert out["steps"][0] == {"rank": 1, "text": "Pay the EMI on time."}


def test_llm_receives_only_the_plan(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    seen = {}
    def spy(payload, language, api_key):
        seen.update(payload=payload, language=language)
        return fake_llm()(payload, language, api_key)
    plan = {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay EMI", "secret": "x"}],
            "shortfall": "0", "unallocated": "0", "notes": [], "cards": ["should not leak"]}
    ex.explain(plan, "hi", llm=spy)
    assert set(seen["payload"]) == {"actions", "shortfall", "unallocated", "notes"}
    assert "secret" not in seen["payload"]["actions"][0]
    assert seen["language"] == "hi"


@pytest.mark.parametrize("bad", [
    {"summary": "Pay ₹4,200 now.", "steps": [{"rank": 1, "text": "ok"}]},        # rupee amount in summary
    {"summary": "ok", "steps": [{"rank": 1, "text": "Pay by 7 Jan."}]},           # a date
    {"summary": "ok", "steps": [{"rank": 1, "text": "स्कोर ५० अंक बढ़ेगा"}]},       # Devanagari digits
    {"summary": "ok", "steps": [{"rank": 2, "text": "wrong rank"}]},             # changed order/rank
    {"summary": "ok", "steps": []},                                              # dropped a step
    {"summary": "ok", "steps": [{"rank": 1, "text": "a"}, {"rank": 2, "text": "extra"}]},  # added a step
    {"summary": "", "steps": [{"rank": 1, "text": "ok"}]},                       # empty
    {"summary": "ok", "steps": [{"rank": 1, "text": "x" * 500}]},                # too long
    "not a dict",
    None,
])
def test_bad_ai_answers_fall_back_to_template(monkeypatch, bad):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    plan = {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay EMI"}], "shortfall": "0", "notes": []}
    out = ex.explain(plan, "en", llm=lambda *a: bad)
    assert out["source"] == "template"


def test_llm_error_falls_back(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    def broken(*a):
        raise ConnectionError("network down")
    plan = {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay EMI"}], "shortfall": "0", "notes": []}
    assert ex.explain(plan, "en", llm=broken)["source"] == "template"


def test_endpoint_with_key_uses_mock_and_caches(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    calls = []
    def counting(payload, language, api_key):
        calls.append(1)
        return fake_llm("Short summary.")(payload, language, api_key)
    monkeypatch.setattr(ex, "call_claude", counting)
    plan = plan_for(client)
    first = post_explain(client, plan).json()
    second = post_explain(client, plan).json()
    assert first["source"] == "ai" and first == second
    assert len(calls) == 1  # second answer came from the cache


def test_empty_plan_uses_template_without_calling(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    out = ex.explain({"actions": [], "shortfall": "0", "notes": []}, "en", llm=lambda *a: 1 / 0)
    assert out["source"] == "template" and out["steps"] == []


# ---------------------------------------------------------------- bad requests

def test_bad_language(client):
    res = post_explain(client, plan_for(client), "fr")
    assert res.status_code == 400 and "language" in res.json()


def test_missing_plan(client):
    res = client.post("/api/explain", {"language": "en"}, format="json")
    assert res.status_code == 400 and "plan" in res.json()


def test_bad_action_type(client):
    plan = plan_for(client)
    plan["actions"][0]["type"] = "buy_crypto"
    res = post_explain(client, plan)
    assert res.status_code == 400 and "type" in res.json()["plan"]["actions"][0]


def test_explain_get_not_allowed(client):
    assert client.get("/api/explain").status_code == 405
