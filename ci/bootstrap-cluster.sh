#!/usr/bin/env bash
set -euo pipefail
: "${ACEEST_CONTEXT:?set ACEEST_CONTEXT to the approved lab cluster}"

helm upgrade --install aceest-gateway \
    oci://docker.io/envoyproxy/gateway-helm \
    --version v1.10.0 \
    --kube-context "$ACEEST_CONTEXT" \
    --namespace envoy-gateway-system --create-namespace \
    --wait --timeout 5m

kubectl --context "$ACEEST_CONTEXT" apply -f k8s/namespace.yaml
kubectl --context "$ACEEST_CONTEXT" apply -f k8s/storage.yaml -f k8s/services.yaml -f k8s/gateway.yaml
kubectl --context "$ACEEST_CONTEXT" apply -f k8s/routes.yaml
kubectl --context "$ACEEST_CONTEXT" -n aceest wait gateway/aceest --for=condition=Programmed --timeout=180s
