#!/usr/bin/env bash
# Checks every client against the shared base: the Python and TypeScript SDKs, the Harbor
# adapter and zeishctl. Runs them at the same time and prints the output of what failed.
#
# Usage: sdks/spec/check.sh
# Requirements: node, uv and cargo.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LOGS="$(mktemp -d)"
trap 'rm -rf "${LOGS}"' EXIT

spec() { node "${ROOT}/sdks/spec/generate.mjs" --check; }
python() {
  cd "${ROOT}/sdks/python" && uv sync --locked --all-packages &&
    uv run --no-sync ruff check zeish harbor-zeish &&
    uv run --no-sync --directory zeish pytest -q &&
    uv run --no-sync --directory harbor-zeish pytest -q
}
typescript() {
  cd "${ROOT}/sdks/typescript/sdk" && { [[ -d node_modules ]] || npm ci; } &&
    npm run typecheck && npm test
}
zeishctl() { cd "${ROOT}/cmd/zeishctl" && cargo test --locked --bin zeishctl; }

checks=(spec python typescript zeishctl)
pids=()
for check in "${checks[@]}"; do
  "${check}" >"${LOGS}/${check}" 2>&1 &
  pids+=($!)
done

status=0
for i in "${!checks[@]}"; do
  if wait "${pids[$i]}"; then
    echo "ok      ${checks[$i]}"
  else
    echo "FAILED  ${checks[$i]}"
    cat "${LOGS}/${checks[$i]}"
    status=1
  fi
done
exit "${status}"
