#!/bin/sh
set -eu
umask 077

readonly OPTIONS_FILE="/data/options.json"
# Private App storage: unlike addon_config, other Apps cannot browse it.
readonly VAULT_DIR="/data/vaultwarden"
readonly TLS_DIR="/tmp/vaultwarden-tls"
readonly CERT_CHECK_SECONDS="${CERT_CHECK_SECONDS:-3600}"

child_pid=""

log() {
  level="$1"
  shift
  echo "$(date '+%Y-%m-%dT%H:%M:%S%z') [Vaultwarden App] ${level}: $*"
}

fatal() {
  log ERROR "$*"
  exit 1
}

option() {
  # Not "// empty": that would also discard a false boolean.
  jq -r --arg key "$1" '.[$key] | if . == null then "" else tostring end' "${OPTIONS_FILE}"
}

check_ssl_name() {
  case "$2" in
    "" | /* | ../* | */../* | */.. | ..)
      fatal "$1 must be a file name relative to the Home Assistant ssl folder"
      ;;
  esac
}

fingerprint() {
  cat "${CERT_SOURCE}" "${KEY_SOURCE}" 2>/dev/null | sha256sum
}

# Refuses a missing, mismatched, expired or half-renewed pair, and otherwise
# copies it where the unprivileged service can read it.
install_certificate() {
  [ -s "${CERT_SOURCE}" ] && [ -s "${KEY_SOURCE}" ] || return 1
  cert_public="$(openssl x509 -in "${CERT_SOURCE}" -noout -pubkey 2>/dev/null)" || return 1
  key_public="$(openssl pkey -in "${KEY_SOURCE}" -passin pass: -pubout 2>/dev/null)" || return 1
  [ "${cert_public}" = "${key_public}" ] || return 1
  openssl x509 -in "${CERT_SOURCE}" -noout -checkend 0 >/dev/null 2>&1 || return 1

  cat "${CERT_SOURCE}" > "${TLS_DIR}/cert.pem.new" || return 1
  openssl pkey -in "${KEY_SOURCE}" -passin pass: \
    -out "${TLS_DIR}/key.pem.new" 2>/dev/null || return 1
  chgrp vaultwarden "${TLS_DIR}/cert.pem.new" "${TLS_DIR}/key.pem.new" || return 1
  chmod 0640 "${TLS_DIR}/cert.pem.new" "${TLS_DIR}/key.pem.new" || return 1
  mv "${TLS_DIR}/cert.pem.new" "${TLS_DIR}/cert.pem" || return 1
  mv "${TLS_DIR}/key.pem.new" "${TLS_DIR}/key.pem" || return 1
}

start_service() {
  su-exec vaultwarden:vaultwarden /start.sh &
  child_pid=$!
}

stop_service() {
  if [ -n "${child_pid}" ]; then
    kill -TERM "${child_pid}" 2>/dev/null || true
    wait "${child_pid}" || true
    child_pid=""
  fi
}

shutdown() {
  trap - TERM INT
  log INFO "Stopping"
  stop_service
  exit 0
}

[ -r "${OPTIONS_FILE}" ] || fatal "App options are not readable"

DOMAIN="$(option domain)"
DOMAIN="${DOMAIN%/}"
certfile="$(option certfile)"
keyfile="$(option keyfile)"
SIGNUPS_ALLOWED="$(option signups_allowed)"

printf '%s\n' "${DOMAIN}" | grep -Eq '^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?$' \
  || fatal "Set domain to the exact address used by clients, for example https://vault.example.com:7277"
check_ssl_name certfile "${certfile}"
check_ssl_name keyfile "${keyfile}"
readonly CERT_SOURCE="/ssl/${certfile}"
readonly KEY_SOURCE="/ssl/${keyfile}"

# A config.json written by the official admin page silently overrides every
# setting below. This App never enables that page, so the file is unexpected.
if su-exec vaultwarden:vaultwarden test -e "${VAULT_DIR}/config.json"; then
  fatal "Unexpected config.json in the vault data: it would override the App settings"
fi

if [ ! -d "${VAULT_DIR}" ]; then
  mkdir -m 0700 "${VAULT_DIR}"
  chown vaultwarden:vaultwarden "${VAULT_DIR}"
fi
# /data is owned by the Supervisor and must stay traversable by the service.
su-exec vaultwarden:vaultwarden test -w "${VAULT_DIR}" \
  || fatal "The vault data folder is not writable by the service account"

mkdir -p "${TLS_DIR}"
chgrp vaultwarden "${TLS_DIR}"
chmod 0750 "${TLS_DIR}"
current_fingerprint="$(fingerprint)"
install_certificate \
  || fatal "Certificate ${certfile} or key ${keyfile} is missing, unreadable, expired, invalid or mismatched in the ssl folder"

export DOMAIN SIGNUPS_ALLOWED
export DATA_FOLDER="${VAULT_DIR}"
export ROCKET_ADDRESS="0.0.0.0"
export ROCKET_PORT="7277"
export ROCKET_TLS="{certs=\"${TLS_DIR}/cert.pem\",key=\"${TLS_DIR}/key.pem\"}"
# Clients connect directly: a forwarded address header can only be forged.
export IP_HEADER="none"
export INVITATIONS_ALLOWED="false"
export SHOW_PASSWORD_HINT="false"
export LOG_TIMESTAMP_FORMAT="%Y-%m-%dT%H:%M:%S%z"

if [ "${SIGNUPS_ALLOWED}" = "true" ]; then
  log WARNING "Account creation is open: disable signups_allowed once your account exists"
fi

trap shutdown TERM INT
log INFO "Starting Vaultwarden as an unprivileged user on HTTPS port 7277"
start_service

elapsed=0
rejected_fingerprint=""
while kill -0 "${child_pid}" 2>/dev/null; do
  # A background sleep keeps the shell responsive to SIGTERM.
  sleep 5 &
  wait $! || true
  elapsed=$((elapsed + 5))
  [ "${elapsed}" -ge "${CERT_CHECK_SECONDS}" ] || continue
  elapsed=0

  new_fingerprint="$(fingerprint)"
  [ "${new_fingerprint}" != "${current_fingerprint}" ] || continue
  if install_certificate; then
    current_fingerprint="${new_fingerprint}"
    rejected_fingerprint=""
    log INFO "Certificate renewed: restarting Vaultwarden to load it"
    stop_service
    start_service
  elif [ "${new_fingerprint}" != "${rejected_fingerprint}" ]; then
    rejected_fingerprint="${new_fingerprint}"
    log WARNING "The new certificate is not usable yet: keeping the previous one"
  fi
done

status=0
wait "${child_pid}" || status=$?
log ERROR "Vaultwarden stopped unexpectedly (status ${status})"
[ "${status}" -ne 0 ] || status=1
exit "${status}"
