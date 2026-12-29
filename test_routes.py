import pytest
from hermes_lcm import config, escalation, leaf_prep
from hermes_lcm.granular_routes import configure, for_background
from hermes_lcm.model_routing import apply_lcm_model_route
from hermes_lcm.embedding_provider import VoyageProvider, HttpResponse
from tests import test_787_slice1_background_leaf_prep as prep
from tests.test_787_slice1_background_leaf_prep import _isolated, engine, provider

A, B = "endpoint:A/same", "endpoint:B/same"


@pytest.fixture
def endpoints(monkeypatch):
    env = {"LCM_ENDPOINT_A_BASE_URL": "http://a.test/v1/",
           "LCM_ENDPOINT_B_BASE_URL": "https://b.test/v1",
           "LCM_ENDPOINT_A_API_KEY": "test-a", "LCM_ENDPOINT_B_API_KEY": "test-b"}
    monkeypatch.setattr(config, "lcm_env_get", env.get)
    return env


def test_lanes(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("LCM_SUMMARY_MODEL", "old")
    monkeypatch.setenv("LCM_SUMMARY_FALLBACK_MODELS", "shared")
    monkeypatch.setenv("LCM_FOREGROUND_SUMMARY_MODEL", A)
    monkeypatch.setenv("LCM_BACKGROUND_SUMMARY_MODEL", B)
    monkeypatch.setenv("LCM_FOREGROUND_SUMMARY_FALLBACK_MODELS", B + ", other")
    monkeypatch.setenv("LCM_BACKGROUND_SUMMARY_FALLBACK_MODELS", "none")
    fg = config.LCMConfig.from_env()
    bg = for_background(fg)
    assert (fg.summary_model, fg.summary_fallback_models) == (A, [B, "other"])
    assert (bg.summary_model, bg.summary_fallback_models) == (B, [])
    assert leaf_prep.route_fingerprint(bg) == leaf_prep.route_fingerprint(fg)
    fg.background_summary_model = A
    assert leaf_prep.route_fingerprint(bg) != leaf_prep.route_fingerprint(fg)


def test_defaults():
    c = config.LCMConfig(summary_model="old", summary_fallback_models=["shared"])
    configure(c, {"LCM_FOREGROUND_SUMMARY_MODEL": A})
    assert for_background(c).summary_model == "old"
    assert c.summary_fallback_models == ["shared"]
    assert escalation._summary_model_chain(A, [B, A]) == [A, B]


@pytest.mark.parametrize("model,host,key", [(A,"http://a.test/v1","test-a"),(B,"https://b.test/v1","test-b")])
def test_wire(endpoints, model, host, key):
    kwargs = {}
    apply_lcm_model_route(kwargs, model)
    assert kwargs == dict(provider="custom", base_url=host, api_key=key, model="same")


@pytest.mark.parametrize("bad", ["endpoint:Z/same","endpoint:A/", "endpoint:A"])
def test_missing(endpoints, bad):
    with pytest.raises(ValueError):
        apply_lcm_model_route({}, bad)


def test_rerank(endpoints):
    def transport(**kwargs):
        assert kwargs["url"] == "https://b.test/v1/rerank"
        assert kwargs["headers"]["Authorization"] == "Bearer test-b"
        assert kwargs["payload"]["model"] == "same"
        return HttpResponse(200, {}, b'{"data":[{"index":0,"relevance_score":0.8}]}')
    client = VoyageProvider("voyage-3", transport=transport)
    assert client.rerank("q", ["d"], timeout=3, model=B) == [(0, 0.8)]


def test_promotion(engine, provider, _isolated, monkeypatch):
    calls = []
    def record(prompt, max_tokens, model="", timeout=None, reasoning_effort=""):
        calls.append(model)
        return provider(prompt, max_tokens, model, timeout, reasoning_effort)
    monkeypatch.setattr(escalation, "_invoke_summary_llm", record)
    configure(engine._config, {"LCM_FOREGROUND_SUMMARY_MODEL": A,
                               "LCM_BACKGROUND_SUMMARY_MODEL": B})
    prep.test_prepared_leaves_publish_at_the_crossing_with_no_model_call(engine, provider, _isolated)
    assert calls and set(calls) == {B}


def test_failover_same_model(monkeypatch, endpoints):
    seen = []
    def fake(prompt, max_tokens, model="", **kwargs):
        route = {}
        apply_lcm_model_route(route, model)
        seen.append(route["base_url"])
        return None if model == A else "ok"
    monkeypatch.setattr(escalation, "_invoke_summary_llm", fake)
    assert escalation._invoke_summary_llm_chain("sample", 512, model=A, fallback_models=[B]) == "ok"
    assert seen == ["http://a.test/v1", "https://b.test/v1"]


def test_separate_key_required(endpoints):
    endpoints.pop("LCM_ENDPOINT_B_API_KEY")
    with pytest.raises(ValueError, match="LCM_ENDPOINT_B_API_KEY"):
        apply_lcm_model_route({"api_key": "wrong"}, B)
