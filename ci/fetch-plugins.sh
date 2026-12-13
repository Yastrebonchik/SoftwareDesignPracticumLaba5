#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .plugins
xargs -n3 -P4 bash -ec '
    name=$1 version=$2 digest=$3
    file=.plugins/$name.jpi
    if [[ -f $file ]] && echo "$digest  $file" | sha256sum --check --status; then exit 0; fi
    curl -fLsS --retry 3 --retry-all-errors --connect-timeout 10 --max-time 120 \
        -o "$file.part" "https://updates.jenkins.io/download/plugins/$name/$version/$name.hpi"
    echo "$digest  $file.part" | sha256sum --check --status
    mv "$file.part" "$file"
' _ < plugins.lock
