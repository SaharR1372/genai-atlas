#!/bin/bash
# SSH to GitHub for the updater's git calls, with two routes: port 22, or, when that does not answer
# in time, GitHub's SSH service on port 443 (ssh.github.com). The host key is checked against
# github.com's on both routes. Used as GIT_SSH_COMMAND (with GIT_SSH_VARIANT=ssh).
KEY="${DEPLOY_KEY:-$HOME/.ssh/genai_atlas_deploy}"
T="${GITHUB_SSH_TIMEOUT:-15}"
base=(-i "$KEY" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o BatchMode=yes
      -o "ConnectTimeout=$T" -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
route=()
ssh "${base[@]}" -T git@github.com </dev/null >/dev/null 2>&1
if [ "$?" -eq 255 ]; then   # 255: ssh itself failed (GitHub's greeting ends with 1)
  echo "github_ssh: port 22 did not answer; using port 443" >&2
  route=(-o HostName=ssh.github.com -o Port=443 -o HostKeyAlias=github.com)
fi
exec ssh "${base[@]}" ${route[@]+"${route[@]}"} "$@"
