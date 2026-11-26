#!/usr/bin/env bash
set -euo pipefail
: "${TEST_IMAGE:?set TEST_IMAGE}"
mkdir -p evidence
docker build --target test --tag "$TEST_IMAGE" .
container="$(docker create "$TEST_IMAGE")"
trap 'docker rm -f "$container" >/dev/null' EXIT
status=0
docker start -a "$container" || status=$?
docker cp "$container:/tmp/results/coverage.xml" evidence/coverage.xml
docker cp "$container:/tmp/results/test-results.xml" evidence/test-results.xml
exit "$status"
