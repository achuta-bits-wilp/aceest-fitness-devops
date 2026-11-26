#!/usr/bin/env bash
set -euo pipefail
: "${ACEEST_CONTEXT:?set ACEEST_CONTEXT}"
: "${REVISION:?set REVISION}"
image="$(cat evidence/image-digest.txt)"
[[ "$image" =~ @sha256:[a-f0-9]{64}$ ]]
k=(kubectl --context "$ACEEST_CONTEXT" --namespace aceest)

exec > >(tee evidence/deployment.txt) 2>&1
deploy=deployment/aceest-rolling
previous="$("${k[@]}" get "$deploy" --ignore-not-found -o jsonpath='{.spec.template.spec.containers[0].image}')"
if [[ -n "$previous" ]]; then
    "${k[@]}" rollout status "$deploy" --timeout=120s
    "${k[@]}" set image "$deploy" "app=$image"
else
    "${k[@]}" set image --local -f k8s/rolling.yaml "app=$image" -o yaml | "${k[@]}" apply -f -
fi

check_release() {
    "${k[@]}" rollout status "$deploy" --timeout=150s && \
        "${k[@]}" exec "$deploy" -c app -- python -c \
        'import json, sys, urllib.request; base = "http://127.0.0.1:5000"; ready = json.load(urllib.request.urlopen(base + "/readyz", timeout=5)); v = json.load(urllib.request.urlopen(base + "/version", timeout=5)); print(v); sys.exit(0 if ready["status"] == "ready" and v["revision"] == sys.argv[1] else 1)' "$REVISION"
}

if ! check_release; then
    if [[ -n "$previous" && "$previous" != "$image" ]]; then
        echo "Release failed. Restoring $previous"
        "${k[@]}" set image "$deploy" "app=$previous"
        "${k[@]}" rollout status "$deploy" --timeout=150s
    else
        echo "Release failed. No distinct previous release was available."
    fi
    exit 1
fi
"${k[@]}" get "$deploy" -o wide
"${k[@]}" rollout history "$deploy"
