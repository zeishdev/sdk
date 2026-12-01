#!/usr/bin/env bash
set -euo pipefail

report_input() {
  local name="$1" path="$2"
  if [[ -f "$path" ]]; then
    printf '%s=true\n' "$name"
  else
    printf '%s=false\n' "$name"
  fi
}

report_input rest contracts/zeish-public/v1/openapi.json
report_input sandboxd contracts/sandboxd/buf.yaml
