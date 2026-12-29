"""Profile-local endpoint routing for the downstream Hermes plugin."""
import copy
import re
from urllib.parse import urlsplit


def configure(config, env):
    """Keep the original shared settings as defaults for each lane."""
    shared = config.summary_model
    fallbacks = config.summary_fallback_models
    for lane in ("background", "foreground"):
        prefix = "LCM_" + lane.upper() + "_SUMMARY_"
        primary = env.get(prefix + "MODEL", "").strip() or shared
        raw = env.get(prefix + "FALLBACK_MODELS", "").strip()
        chain = list(fallbacks)
        if raw:
            chain = [] if raw.lower() == "none" else [
                part.strip() for part in raw.split(",") if part.strip()
            ]
        if lane == "foreground":
            config.summary_model = primary
            config.summary_fallback_models = chain
        elif primary != shared or raw or any(
            env.get("LCM_FOREGROUND_SUMMARY_" + suffix, "").strip()
            for suffix in ("MODEL", "FALLBACK_MODELS")
        ):
            config.background_summary_model = primary
            config.background_summary_fallback_models = chain
    return config


def for_background(config):
    """Never mutate a foreground engine or its list while a worker runs."""
    snapshot = copy.copy(config)
    model = getattr(config, "background_summary_model", None)
    chain = getattr(config, "background_summary_fallback_models", None)
    if model is not None:
        snapshot.summary_model = model
    if chain is not None:
        snapshot.summary_fallback_models = list(chain)
    return snapshot


def endpoint(model):
    """Resolve explicit aliases only. Do not use another provider's credentials."""
    from .config import lcm_env_get

    value = (model or "").strip()
    if not value.startswith("endpoint:"):
        return None
    alias, _, name = value[len("endpoint:"):].partition("/")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", alias) or not name.strip():
        raise ValueError("Expected endpoint:ALIAS/model")
    prefix = "LCM_ENDPOINT_" + alias.upper()
    base = lcm_env_get(prefix + "_BASE_URL", "").strip().rstrip("/")
    key = lcm_env_get(prefix + "_API_KEY", "").strip()
    parts = urlsplit(base)
    if (parts.scheme not in ("http", "https") or not parts.hostname
            or parts.username is not None or parts.query or parts.fragment):
        raise ValueError("Invalid or missing " + prefix + "_BASE_URL")
    if not key:
        raise ValueError("Missing " + prefix + "_API_KEY")
    return dict(provider="custom", base_url=base, api_key=key, model=name.strip())
