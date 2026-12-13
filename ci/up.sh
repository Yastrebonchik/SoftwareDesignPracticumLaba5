#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if (( $# > 1 )) || [[ $# == 1 && $1 != --accept-nexus-eula ]]; then
    echo "Usage: bash ci/up.sh [--accept-nexus-eula]" >&2
    exit 2
fi
bash prepare.sh
docker compose config -q
docker compose up -d --build sonar nexus target
python3 configure-services.py "$@"
# The Jenkins startup hook loads both pipeline definitions on each start.
docker compose up -d --build --force-recreate jenkins
for attempt in {1..120}; do
    if curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:18080/login 2>/dev/null; then
        echo 'Jenkins is ready at http://127.0.0.1:18080'
        exit 0
    fi
    sleep 3
done
docker compose logs --tail=40 jenkins >&2
exit 1
