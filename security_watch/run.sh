#!/usr/bin/with-contenv bashio
set -euo pipefail

export PYTHONDONTWRITEBYTECODE="1"
exec python3 /app/security_watch.py
