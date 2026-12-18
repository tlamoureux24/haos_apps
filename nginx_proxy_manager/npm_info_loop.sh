#!/usr/bin/env bash
# Refresh /share/security_watch/npm_info.json while NPM runs, so a change made
# in the NPM UI (for example turning HTTP/2 off) is published within minutes.
# It runs beside NPM and never affects it: every failure is only logged.
set -u

INTERVAL_SECONDS=300

# Let NPM generate its nginx configuration first.
sleep 60
while true; do
  node /usr/local/lib/ha-npm-info/npm_info.js || true
  sleep "${INTERVAL_SECONDS}"
done
