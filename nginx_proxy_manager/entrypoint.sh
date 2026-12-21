#!/usr/bin/env bash
set -euo pipefail

# Home Assistant persists /data. NPM normally expects a second Docker volume at
# /etc/letsencrypt, so keep that directory inside the persistent app data too.
mkdir -p /data/letsencrypt

# logrotate remembers in /var/lib/logrotate when it last rotated each log. Home
# Assistant recreates the container at every start (cold backups included), so
# without a persistent state the weekly rotation is never due and logs grow
# forever. The image links that directory here.
mkdir -p /data/logrotate

if [[ ! -L /etc/letsencrypt ]] || [[ "$(readlink /etc/letsencrypt)" != "/data/letsencrypt" ]]; then
  echo "FATAL: /etc/letsencrypt is not linked to /data/letsencrypt" >&2
  exit 1
fi

# Publish the NPM facts read by the Security Watch app. The loop runs in the
# background and can never stop NPM from starting.
if [[ -d /share ]]; then
  /usr/local/bin/ha-npm-info-loop &
fi

exec /init "$@"
