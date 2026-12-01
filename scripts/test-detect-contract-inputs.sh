#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
fixture="$(mktemp -d)"
trap 'rm -rf -- "$fixture"' EXIT
cd -- "$fixture"

check_inputs() {
  printf 'rest=%s\nsandboxd=%s\n' "$1" "$2" > expected
  bash "$script_dir/detect-contract-inputs.sh" > actual
  diff -u expected actual
}

check_inputs false false
mkdir -p contracts/{zeish-public/v1,sandboxd}
touch contracts/zeish-public/v1/openapi.json
check_inputs true false
touch contracts/sandboxd/buf.yaml
check_inputs true true
rm contracts/zeish-public/v1/openapi.json
check_inputs false true
mkdir contracts/zeish-public/v1/openapi.json
check_inputs false true
