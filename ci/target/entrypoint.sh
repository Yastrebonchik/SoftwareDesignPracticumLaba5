#!/usr/bin/env bash
set -euo pipefail
install -m 600 /run/host-key /etc/ssh/ssh_host_ed25519_key
install -d -o notes -g notes -m 700 /home/notes/.ssh
install -o notes -g notes -m 600 /run/deploy-key.pub /home/notes/.ssh/authorized_keys
if [[ -x /opt/notes/app.sh ]]; then
    runuser -u notes -- /opt/notes/app.sh start
fi
exec /usr/sbin/sshd -D -e -o AllowUsers=notes -o AuthenticationMethods=publickey \
    -o DisableForwarding=yes -o PermitRootLogin=no
