#!/usr/bin/env bash
# Run from the downstream root against a disposable checkout in src.
set -euo pipefail
python build.py src
mkdir -p dist
(
  cd src
  bash ../test.sh
  git add -- config.py model_routing.py leaf_prep.py embedding_provider.py granular_routes.py
  tree=$(git write-tree)
  git archive --format=tar --prefix=hermes-lcm-x/ "$tree" -- . ':!tests' ':!.github' ':!.agents' ':!bench' ':!benchmarks' | gzip -n > ../dist/hermes-lcm-x.tar.gz
)
cd dist
tar -tzf hermes-lcm-x.tar.gz > contents.txt
for file in plugin.yaml __init__.py LICENSE granular_routes.py; do
  grep -Fxq "hermes-lcm-x/$file" contents.txt
done
if grep -E '^hermes-lcm-x/(agent/|\.git/|\.env$)' contents.txt; then exit 1; fi
shasum -a 256 hermes-lcm-x.tar.gz > SHA256SUMS
