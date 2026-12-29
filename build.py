"""Apply the overlay to a disposable checkout. Stop on ambiguous upstream changes."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1]).resolve()
source = Path(__file__).resolve().parent
if (root / "granular_routes.py").exists() or not (root / "plugin.yaml").read_text().startswith("name: hermes-lcm-x\n"):
    raise SystemExit("Expected a fresh LCM-X checkout")


def edit(file, old, new):
    path = root / file
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"Upstream changed in {file}: expected one {old!r}")
    path.write_text(text.replace(old, new))


edit("config.py", "    @classmethod\n    def from_env(cls)", """    background_summary_model: str | None = None
    background_summary_fallback_models: list[str] | None = None

    @classmethod
    def from_env(cls)""")
edit("config.py", "        return c\n", """        from .granular_routes import configure
        return configure(c, lcm_env())
""")
edit("leaf_prep.py", "    config = copy.copy(engine._config)", """    from .granular_routes import for_background
    config = for_background(engine._config)""")
edit("leaf_prep.py", '    values = [\n        getattr(config, name, None)', """    # The consumer must verify the same preparation policy as the producer.
    from .granular_routes import for_background
    config = for_background(config)
    values = [
        getattr(config, name, None)""")
edit("model_routing.py", "    route = parse_lcm_model_override(model)", """    from .granular_routes import endpoint
    explicit = endpoint(model)
    if explicit:
        call_kwargs.update(explicit)
        return
    route = parse_lcm_model_override(model)""")
edit("embedding_provider.py", '        url=_VOYAGE_RERANK_URL,', '        url=rerank_url,')
edit("embedding_provider.py", '''        api_key = lcm_env_get("VOYAGE_API_KEY", "").strip()
        if not api_key:
            raise VoyageError("auth", "VOYAGE_API_KEY is not set")
        payload: dict[str, Any] = {
            "model": str(model),''', '''        from .granular_routes import endpoint
        explicit = endpoint(model)
        rerank_url = _VOYAGE_RERANK_URL
        if explicit:
            rerank_url = explicit["base_url"] + "/rerank"
            api_key = explicit["api_key"]
            model = explicit["model"]
        else:
            api_key = lcm_env_get("VOYAGE_API_KEY", "").strip()
        if not api_key:
            raise VoyageError("auth", "VOYAGE_API_KEY is not set")
        payload: dict[str, Any] = {
            "model": str(model),''')
shutil.copyfile(source / "routes.py", root / "granular_routes.py")
shutil.copyfile(source / "test_routes.py", root / "tests/test_granular_routes.py")
