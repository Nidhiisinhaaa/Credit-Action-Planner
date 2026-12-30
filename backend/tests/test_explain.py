"""'Explain simply' tests. These never call a real LLM: a guard fails any attempt."""
import copy
import json
import re
from datetime import date

import pytest
from rest_framework.test import APIClient

from planner import explain as ex
from planner.profiles import build_profiles

DEMO_DAY = date(2027, 1, 7)
REAL_CALL_GROQ = ex.call_groq


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Block the real API in every test and start with an empty cache."""
    def boom(*args, **kwargs):
        raise AssertionError("tests must never call the real LLM API")
    monkeypatch.setattr(ex, "call_claude", boom)
    monkeypatch.setattr(ex, "call_groq", boom)
    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", boom)
    monkeypatch.setattr(ex.urllib.request, "urlopen", boom)
    for var in ("ANTHROPIC_API_KEY", "GROQ_API_KEY", "CAP_LLM_PROVIDER", "CAP_LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    ex._cache.clear()
    from django.core.cache import cache
    cache.clear()  # rate-limit counters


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
    def call(payload, language, api_key, model):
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
    def spy(payload, language, api_key, model):
        seen.update(payload=payload, language=language)
        return fake_llm()(payload, language, api_key, model)
    plan = {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay EMI", "secret": "x"}],
            "shortfall": "0", "unallocated": "0", "notes": [], "cards": ["should not leak"]}
    ex.explain(plan, "hi", llm=spy)
    assert set(seen["payload"]) == {"actions", "money_falls_short"}
    assert set(seen["payload"]["actions"][0]) == {"rank", "type", "impact", "account", "partial"}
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
    {"summary": "Pay five thousand rupees.", "steps": [{"rank": 1, "text": "ok"}]},  # amount in words
    {"summary": "ok", "steps": [{"rank": 1, "text": "दो हज़ार रुपये भरें"}]},          # Hindi amount in words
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
    def counting(payload, language, api_key, model):
        calls.append(1)
        return fake_llm("Short summary.")(payload, language, api_key, model)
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


# ---------------------------------------------------------------- providers (Groq / Anthropic)

import io
import json as _json
import time
import urllib.error


def one_step_plan():
    return {"actions": [{"rank": 1, "type": "pay_due", "title": "Pay EMI"}], "shortfall": "0", "notes": []}


@pytest.mark.parametrize("env, expected", [
    ({}, ("anthropic", "", "claude-opus-5-6")),
    ({"GROQ_API_KEY": "g"}, ("groq", "g", "openai/gpt-oss-120b")),
    ({"CAP_LLM_PROVIDER": "groq", "GROQ_API_KEY": "g", "CAP_LLM_MODEL": "llama-x"}, ("groq", "g", "llama-x")),
    ({"CAP_LLM_PROVIDER": "anthropic", "GROQ_API_KEY": "g", "ANTHROPIC_API_KEY": "a"},
     ("anthropic", "a", "claude-opus-5-6")),
    ({"CAP_LLM_PROVIDER": "GROQ", "ANTHROPIC_API_KEY": "a"}, ("groq", "", "openai/gpt-oss-120b")),  # wrong key var
])
def test_provider_settings(monkeypatch, env, expected):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert ex.settings() == expected


def test_groq_selected_uses_call_groq(monkeypatch):
    monkeypatch.setenv("CAP_LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    used = {}
    def groq(payload, language, api_key, model):
        used.update(key=api_key, model=model)
        return fake_llm()(payload, language, api_key, model)
    monkeypatch.setattr(ex, "call_groq", groq)
    out = ex.explain(one_step_plan(), "en")
    assert out["source"] == "ai" and out["provider"] == "groq" and out["model"] == "openai/gpt-oss-120b"
    assert used == {"key": "test-key", "model": "openai/gpt-oss-120b"}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def groq_reply(content, finish="stop"):
    return FakeResponse(_json.dumps({"choices": [{"finish_reason": finish,
                                                  "message": {"content": _json.dumps(content)}}]}).encode())


def test_call_groq_request_shape(monkeypatch):
    seen = {}
    def urlopen(req, timeout):
        seen.update(url=req.full_url, auth=req.get_header("Authorization"), timeout=timeout,
                    body=_json.loads(req.data))
        return groq_reply({"summary": "s", "steps": [{"rank": 1, "text": "t"}]})
    monkeypatch.setattr(ex.urllib.request, "urlopen", urlopen)
    out = REAL_CALL_GROQ({"actions": []}, "hi", "test-key", "openai/gpt-oss-120b")
    assert out == {"summary": "s", "steps": [{"rank": 1, "text": "t"}]}
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["auth"] == "Bearer test-key" and seen["timeout"] == 5.0
    body = seen["body"]
    assert body["model"] == "openai/gpt-oss-120b" and body["reasoning_effort"] == "low"
    assert body["response_format"]["type"] == "json_schema" and body["response_format"]["json_schema"]["strict"]
    assert "Hindi" in body["messages"][1]["content"]


def test_call_groq_cut_off_reply_is_unusable(monkeypatch):
    monkeypatch.setattr(ex.urllib.request, "urlopen", lambda req, timeout: groq_reply({}, finish="length"))
    assert REAL_CALL_GROQ({"actions": []}, "en", "k", "m") is None


@pytest.mark.parametrize("error", [
    urllib.error.HTTPError(ex.GROQ_URL, 401, "Invalid API Key", {}, None),     # wrong key
    urllib.error.HTTPError(ex.GROQ_URL, 429, "Too Many Requests", {}, None),   # rate limit
    urllib.error.HTTPError(ex.GROQ_URL, 503, "Unavailable", {}, None),
    urllib.error.URLError("getaddrinfo failed"),                                # no internet
    TimeoutError("timed out"),
])
def test_groq_failures_fall_back_to_template(monkeypatch, error):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    def urlopen(req, timeout):
        raise error
    monkeypatch.setattr(ex, "call_groq", REAL_CALL_GROQ)  # real code path, fake network below
    monkeypatch.setattr(ex.urllib.request, "urlopen", urlopen)
    out = ex.explain(one_step_plan(), "en")
    assert out["source"] == "template"


def test_slow_reply_falls_back_after_timeout(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(ex, "TIMEOUT_SECONDS", 0.2)
    def slow(*a):
        time.sleep(1)
        return fake_llm()(*a)
    started = time.monotonic()
    out = ex.explain(one_step_plan(), "en", llm=slow)
    assert out["source"] == "template" and time.monotonic() - started < 0.9


def test_template_answers_are_not_cached(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    assert ex.explain(one_step_plan(), "en", llm=lambda *a: None)["source"] == "template"
    assert ex.explain(one_step_plan(), "en", llm=fake_llm())["source"] == "ai"  # retried, not stuck


def test_cache_is_per_language(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    calls = []
    def counting(payload, language, api_key, model):
        calls.append(language)
        return fake_llm()(payload, language, api_key, model)
    for lang in ("en", "hi", "en", "hi"):
        ex.explain(one_step_plan(), lang, llm=counting)
    assert calls == ["en", "hi"]


# ---------------------------------------------------------------- rate limits (POST /api/explain)

def _distinct_plans(client, n):
    base = plan_for(client)
    plans = []
    for i in range(n):  # different steps -> different cache keys -> each would call the LLM
        p = copy.deepcopy(base)
        last = p["actions"][-1]["rank"]
        p["actions"] += [{"rank": last + k + 1, "type": "raise_dispute", "title": "Dispute",
                          "amount": None, "do_by_date": None, "impact": "Medium"} for k in range(i)]
        plans.append(p)
    return plans


def _mock_ai(monkeypatch, calls):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    def counting(payload, language, api_key, model):
        calls.append(1)
        return fake_llm()(payload, language, api_key, model)
    monkeypatch.setattr(ex, "call_groq", counting)


def test_per_ip_limit_gives_template(client, monkeypatch):
    calls = []
    _mock_ai(monkeypatch, calls)
    sources = [post_explain(client, p).json() for p in _distinct_plans(client, 6)]
    assert [r["source"] for r in sources] == ["ai"] * 5 + ["template"]
    assert sources[-1]["reason"] == "rate_limited" and len(calls) == 5


def test_per_ip_limit_is_per_ip(client, monkeypatch):
    calls = []
    _mock_ai(monkeypatch, calls)
    plans = _distinct_plans(client, 7)
    for p in plans[:5]:
        post_explain(client, p)
    other = client.post("/api/explain", {"plan": plans[5], "language": "en"}, format="json",
                        REMOTE_ADDR="10.0.0.99")
    assert other.json()["source"] == "ai"


def test_daily_total_limit(client, monkeypatch, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {
        "explain_ip": "100/min", "explain_day": "3/day"}}
    from rest_framework import settings as drf_settings
    from rest_framework.throttling import SimpleRateThrottle
    monkeypatch.setattr(SimpleRateThrottle, "THROTTLE_RATES", drf_settings.api_settings.DEFAULT_THROTTLE_RATES)
    calls = []
    _mock_ai(monkeypatch, calls)
    out = [post_explain(client, p).json()["source"] for p in _distinct_plans(client, 4)]
    assert out == ["ai", "ai", "ai", "template"] and len(calls) == 3


def test_cached_and_no_key_requests_do_not_use_the_limit(client, monkeypatch):
    plan = plan_for(client)
    for _ in range(8):  # no key: template, never counted
        assert post_explain(client, plan).json()["source"] == "template"
    calls = []
    _mock_ai(monkeypatch, calls)
    for _ in range(8):  # same plan + language: one real call, the rest from the cache
        assert post_explain(client, plan).json()["source"] == "ai"
    assert len(calls) == 1


# ---------------------------------------------------------------- health check

def test_healthz(client):
    res = client.get("/healthz")
    assert res.status_code == 200 and res.json() == {"status": "ok"}


# ---------------------------------------------------------------- privacy: labels, not names

def _bank_plan():
    from tests.test_partial import bank_case
    from planner.engine import build_plan
    from planner.serializers import plan_to_dict
    return json.loads(json.dumps(plan_to_dict(build_plan(bank_case()))))


NAMES = ("HDFC Regalia", "ICICI Amazon Pay", "SBI Card", "SBI Personal Loan", "HDFC Car Loan",
         "HDFC", "ICICI", "SBI")


def test_payload_has_labels_no_names_amounts_or_dates():
    import json
    plan = _bank_plan()
    plan["notes"] = ["Trade-off: we put extra money on ICICI Amazon Pay, not SBI Card."]
    payload = ex.llm_payload(plan)
    assert set(payload) == {"actions", "money_falls_short"}  # notes can name unlabelled accounts
    text = json.dumps(payload, ensure_ascii=False)
    assert not any(n in text for n in NAMES)
    assert not any(k in text for k in ("2600", "4200", "2027", "₹", "title", "reason", "amount"))
    assert [a["account"] for a in payload["actions"]] == [
        "Card 1", "Card 2", "Loan 1", "Loan 1", "Loan 2", "Card 1", "Card 2", None]
    assert [a["partial"] for a in payload["actions"]] == [False] * 6 + [True, False]
    assert payload["money_falls_short"] is True


def test_reply_labels_are_turned_back_into_names(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    plan = _bank_plan()
    monkeypatch.setattr(ex, "call_groq", fake_llm(
        summary="Start with Card 1, then Loan 1.",
        texts={7: "This pays only part of the Card 2 due. Call the lender."}))
    out = post_explain(client, plan).json()
    assert out["source"] == "ai"
    assert out["summary"] == "Start with HDFC Regalia, then SBI Personal Loan."
    assert out["steps"][6]["text"] == "This pays only part of the ICICI Amazon Pay due. Call the lender."


def test_unknown_label_with_a_digit_is_rejected(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(ex, "call_groq", fake_llm(summary="Pay Card 9 first."))
    assert post_explain(client, _bank_plan()).json()["source"] == "template"


def test_same_shape_different_names_share_one_call_but_keep_their_names(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    calls = []
    def llm(payload, language, api_key, model):
        calls.append(1)
        return fake_llm(summary="Card 1 comes first.")(payload, language, api_key, model)
    monkeypatch.setattr(ex, "call_groq", llm)
    a = _bank_plan()
    b = json.loads(json.dumps(a).replace("HDFC Regalia", "Axis Flipkart"))
    assert post_explain(client, a).json()["summary"] == "HDFC Regalia comes first."
    assert post_explain(client, b).json()["summary"] == "Axis Flipkart comes first."
    assert len(calls) == 1


def test_partial_step_gets_partial_template_text(client):
    out = post_explain(client, _bank_plan()).json()
    assert out["source"] == "template"
    assert "still unpaid" in out["steps"][6]["text"] and "reported as missed" in out["steps"][6]["text"]
    assert "stays on time" in out["steps"][5]["text"]  # full payment keeps the normal text
    hi = post_explain(client, _bank_plan(), "hi").json()
    assert "बकाया" in hi["steps"][6]["text"]


def test_prompt_forbids_saying_partial_prevents_reporting():
    assert "Never say a partial payment prevents late reporting" in ex.SYSTEM_PROMPT
