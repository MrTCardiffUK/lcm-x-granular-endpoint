set -eu
mkdir -p agent
touch agent/__init__.py
sed -n '/cat > agent\/context_engine.py .*STUB/,/^          STUB$/p' .github/workflows/ci.yml | sed '1d;$d;s/^          //' > agent/context_engine.py
grep -q 'class ContextEngine' agent/context_engine.py
python -m pytest -q tests/test_granular_routes.py tests/test_reasoning_routing.py tests/test_787_slice1_background_leaf_prep.py tests/test_issue_1137_hung_route_circuit.py tests/test_issue_682_summary_route_config_error.py -rx
