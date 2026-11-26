#!/usr/bin/env bash
set -euo pipefail
set +x
: "${IMAGE_REF:?set IMAGE_REF}"
: "${REVISION:?set REVISION}"
: "${RELEASE:?set RELEASE}"
: "${ACEEST_REGISTRY_IMAGE:?set ACEEST_REGISTRY_IMAGE}"

docker build --target runtime \
    --build-arg "ACEEST_VERSION=$RELEASE" \
    --build-arg "ACEEST_REVISION=$REVISION" \
    --tag "$IMAGE_REF" .

if [[ "${ACEEST_LAB_REGISTRY:-}" == "true" ]]; then
    [[ "${ACEEST_CONTEXT:-}" == minikube &&
        "$ACEEST_REGISTRY_IMAGE" == 192.168.49.1:5500/aceest-fitness ]]
    echo 'Publishing to the isolated lab registry'
else
    export DOCKER_CONFIG
    DOCKER_CONFIG="$(mktemp -d)"
    trap 'docker logout >/dev/null 2>&1 || true; rm -f "$DOCKER_CONFIG/config.json"; rmdir "$DOCKER_CONFIG"' EXIT
    printf '%s' "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USERNAME" --password-stdin
fi
docker push "$IMAGE_REF"
digest="$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$IMAGE_REF" \
    | awk -v repository="$ACEEST_REGISTRY_IMAGE" 'index($0, repository "@sha256:") == 1 {print; exit}')"
if [[ ! "$digest" =~ @sha256:[a-f0-9]{64}$ ]]; then
    echo 'Registry digest was not recorded after push' >&2
    exit 1
fi
mkdir -p evidence
printf '%s\n' "$digest" > evidence/image-digest.txt
printf 'Tag: %s\nCommit: %s\nDigest: %s\n' "$IMAGE_REF" "$REVISION" "$digest" | tee evidence/release.txt
