# LCM-X granular endpoints

Downstream build of [electricsheephq/lcm-x](https://github.com/electricsheephq/lcm-x) for Hermes. The same model can run on different servers. Foreground compaction and background leaf/merge preparation each get an ordered list of routes. A foreground turn can reuse a prepared summary when it matches the active background policy and passes the upstream coverage checks.

[Latest plugin archive](https://github.com/MrTCardiffUK/lcm-x-granular-endpoint/releases/latest/download/hermes-lcm-x.tar.gz) · [Build history](https://github.com/MrTCardiffUK/lcm-x-granular-endpoint/actions/workflows/build.yml)

## Install

Download hermes-lcm-x.tar.gz, SHA256SUMS and BUILD.txt from the same release. Check the upstream version and the requires_hermes field in plugin.yaml before upgrading. In a staging directory, run:

```sh
shasum -a 256 -c SHA256SUMS
tar -xzf hermes-lcm-x.tar.gz
```

The extracted hermes-lcm-x directory is the plugin. The source of this repository is the builder. Test in an isolated Hermes profile first. Keep the previous plugin directory and profile settings for rollback. Replace the plugin directory under the profile's plugins folder with the staged directory while the gateway is stopped. Retain the existing Hermes plugin enablement and restart the gateway. An upstream plugin update can replace this build.

## Profile configuration

Set these examples in the profile's private .env. Substitute real URLs and API keys locally. The OpenAI-compatible base URLs include /v1. Each explicit route requires its own configured key. Never commit credentials.

```dotenv
LCM_ENDPOINT_FAST_BASE_URL=http://fast.example:8000/v1
LCM_ENDPOINT_FAST_API_KEY=replace-locally
LCM_ENDPOINT_WORKER_BASE_URL=http://worker.example:8000/v1
LCM_ENDPOINT_WORKER_API_KEY=replace-locally

LCM_BACKGROUND_LEAF_PREP_ENABLED=true
LCM_FOREGROUND_SUMMARY_MODEL=endpoint:FAST/Gemma-4-26B-A4B-it-oQ2h-fp16
LCM_FOREGROUND_SUMMARY_FALLBACK_MODELS=endpoint:WORKER/Gemma-4-26B-A4B-it-oQ2h-fp16
LCM_BACKGROUND_SUMMARY_MODEL=endpoint:WORKER/Gemma-4-26B-A4B-it-oQ2h-fp16
LCM_BACKGROUND_SUMMARY_FALLBACK_MODELS=endpoint:FAST/Gemma-4-26B-A4B-it-oQ2h-fp16
```

Leaving a setting blank inherits LCM_SUMMARY_MODEL or LCM_SUMMARY_FALLBACK_MODELS respectively. Use none for an explicitly empty lane fallback list. Separate fallback entries with commas. Upstream deadlines, retry limits, circuit breakers and Hermes host recovery still apply. A fallback is attempted only when budget permits. Distinct aliases keep the same model on two hosts distinct. Change aliases when replacing a server so previously prepared summaries can be invalidated.

## Other model settings

| Setting | Endpoint selection |
| --- | --- |
| LCM_SUMMARY_MODEL and LCM_SUMMARY_FALLBACK_MODELS | Shared defaults, accepts endpoint:ALIAS/model |
| LCM_EXTRACTION_MODEL | Independent endpoint:ALIAS/model |
| LCM_ASSERTION_EXTRACTION_MODEL | Independent endpoint:ALIAS/model |
| LCM_EXPANSION_MODEL | Independent endpoint:ALIAS/model |
| LCM_SELECTIVE_COMPILER_MODEL | Independent endpoint:ALIAS/model |
| LCM_RERANK_MODEL | endpoint:ALIAS/model uses /rerank with the existing Voyage-compatible adapter. Requires Voyage reranking and its existing provider prerequisites. |
| LCM_EMBEDDING_MODEL | Use upstream LCM_EMBEDDING_BASE_URL and LCM_EMBEDDING_API_KEY_ENV with the OpenAI-compatible embedding provider. Keep the model name plain. |

Each LLM setting also accepts legacy model names or Hermes provider/model syntax. The foreground setting becomes the active summary default for other operations that inherit it, including repairs. Background routing covers the preparation worker only. Setting a route does not enable a disabled feature. Hindsight is independent.

## Build and verify

Actions checks the latest stable upstream GitHub release daily at 05:23 UTC and on main pushes, pull requests and manual runs. Scheduled builds skip an already published version. Only main can publish. Each release identifies the upstream tag and overlay revision. BUILD.txt records both commit IDs. A changed patch anchor or failed test blocks publication. No deployment to Hermes is automated.

To reproduce from the repository root with Python 3.11, Git, Bash and shasum:

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install pytest numpy hypothesis PyYAML
git clone --depth 1 --branch v0.34.2 https://github.com/electricsheephq/lcm-x.git src
bash package.sh
```

Use a fresh disposable src checkout each time. The test suite uses upstream's Hermes context-engine stub and synthetic requests. It exercises cross-host fallback, route validation, background promotion, hung routes and reasoning settings. It does not benchmark live inference. The archive retains the upstream MIT licence and attribution.
