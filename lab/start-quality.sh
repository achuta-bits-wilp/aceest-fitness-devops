#!/usr/bin/env bash
set -euo pipefail
case "$(uname -s)" in
    Linux) ;;
    *) echo 'Run this inside the Linux lab' >&2; exit 1 ;;
esac

if (( $(sysctl -n vm.max_map_count) < 524288 )); then
    echo 'Run sudo sysctl -w vm.max_map_count=524288 in the lab and try again.' >&2
    exit 1
fi

mkdir -p .local
if [[ ! -f .local/sonar.env ]]; then
    umask 077
    printf 'SONAR_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" > .local/sonar.env
fi
docker compose --env-file .local/sonar.env -f lab/sonarqube.compose.yaml up -d
echo 'SonarQube will be ready at http://127.0.0.1:9000 after startup.'
echo 'Use http://127.0.0.1:8081/sonarqube-webhook/ once Jenkins is running on this host.'
