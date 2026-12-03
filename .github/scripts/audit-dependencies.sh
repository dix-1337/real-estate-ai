#!/usr/bin/env bash
set -euo pipefail

audit_dir=$(mktemp -d)
trap 'rm -rf -- "$audit_dir"' EXIT

uv export --directory backend --locked --format requirements-txt --no-emit-project \
  --output-file "$audit_dir/requirements.txt"

audit_status=0
uv run --directory backend --locked --isolated --only-group audit pip-audit \
  --strict --no-deps --disable-pip --format json --progress-spinner off \
  -r "$audit_dir/requirements.txt" -o "$audit_dir/python.json" || audit_status=$?

# A findings exit is expected during MVP. Require a complete report even on exit 1.
jq -e '.dependencies | type == "array" and length > 0 and all(.[]; has("vulns"))' \
  "$audit_dir/python.json" >/dev/null
if (( audit_status != 0 )); then
  (( audit_status == 1 ))
  jq -e 'any(.dependencies[]; (.vulns | length) > 0)' "$audit_dir/python.json" >/dev/null
fi
jq -r '.dependencies[] | . as $package | .vulns[] | "\($package.name) \($package.version) \(.id)"' \
  "$audit_dir/python.json"

npm --prefix frontend audit --audit-level=none
npm --prefix tools/openapi audit --audit-level=none
