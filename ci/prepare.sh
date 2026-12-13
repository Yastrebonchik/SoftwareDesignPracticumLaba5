#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
mkdir -p .state/jenkins
if [[ ! -e .env ]]; then
    for var in SONAR_DB_PASSWORD NOTES_DB_PASSWORD; do
        echo "$var=$(openssl rand -hex 24)"
    done > .env
    echo "LAB_GID=$(id -g)" >> .env
fi
for name in sonar-admin nexus-admin jenkins/admin jenkins/nexus; do
    if [[ ! -s .state/$name ]]; then printf 'Aa1!%s\n' "$(openssl rand -hex 24)" > ".state/$name"; fi
done
for key in .state/jenkins/deploy-key .state/host-key; do
    if [[ ! -e "$key" ]]; then ssh-keygen -q -t ed25519 -N '' -f "$key" -C lab5; fi
done
# The Jenkins image runs as uid 1000. Only this protected subdirectory is mounted.
umask 027
chmod 750 .state/jenkins
sed -n 's/^NOTES_DB_PASSWORD=//p' .env > .state/jenkins/notes-db
test -s .state/jenkins/notes-db
awk '{print "target", $1, $2}' .state/host-key.pub > .state/jenkins/known_hosts
chmod 640 .state/jenkins/{admin,nexus,deploy-key,notes-db,known_hosts}
# Local runs use an explicit allowlist. Never copy .env, .git or Jenkins secrets.
mkdir -p .state/jenkins/source/ci
install -m 640 Jenkinsfile.build Jenkinsfile.deploy .state/jenkins/source/ci/
# Maven may skip unfiltered resources with an mtime of zero. Use the POM build date.
tar -C .. --sort=name --mtime=2026-10-26T00:00:00Z --owner=0 --group=0 --mode='a=rX,u+w' \
    -cf .state/jenkins/source/source.tar app/pom.xml app/src ansible ci/inventory.yml
bash fetch-plugins.sh
