#!/usr/bin/env bash
# Runs the image against simulated BMS, a real MQTT broker and a pretended
# Supervisor, first in read only mode then with changes allowed.
#
#   scripts/smoke.sh IMAGE [PROFILE]
#
# PROFILE is the name of an AppArmor profile already loaded in the kernel: the
# app then runs under it, in enforce mode, and nothing may be denied to it.
# ENGINE=podman runs it on a computer without Docker.
set -euo pipefail

image="$1"
profile="${2:-}"
engine="${ENGINE:-docker}"
app="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
network="jkbms-smoke"
confined=()
[[ -z "${profile}" ]] || confined=(--security-opt "apparmor=${profile}")

cleanup() {
  "${engine}" logs jkbms-app 2>&1 | tail -n 40 || true
  "${engine}" rm -f -v jkbms-app jkbms-mqtt jkbms-supervisor jkbms-converter >/dev/null 2>&1 || true
  "${engine}" network rm "${network}" >/dev/null 2>&1 || true
  as_root 'rm -rf /w/data /w/mqtt' || true
  rm -rf "${work}"
}
as_root() { "${engine}" run --rm --volume "${work}:/w" --entrypoint sh "${image}" -c "$1"; }
trap cleanup EXIT

run() { "${engine}" run --network "${network}" "$@"; }
helper() { run --volume "${app}/tests:/tests:ro" --volume "${app}/app:/app:ro" --entrypoint python3 "$@"; }

"${engine}" network create --subnet 172.30.32.0/23 "${network}" >/dev/null
mkdir "${work}/data" "${work}/mqtt"
chmod 755 "${work}" "${work}/mqtt"
# In Home Assistant /data belongs to root, and the app has no capability to write elsewhere.
touch "${work}/data/options.json"
as_root 'chown 0:0 /w/data; chmod 755 /w/data'
printf 'listener 1883\nallow_anonymous false\npassword_file /mosquitto/config/passwd\n' >"${work}/mqtt/mosquitto.conf"
"${engine}" run --rm --volume "${work}/mqtt:/c" --entrypoint sh docker.io/library/eclipse-mosquitto:2 \
  -c 'mosquitto_passwd -b -c /c/passwd addons test-only 2>/dev/null; chmod 644 /c/passwd'
run -d --name jkbms-mqtt --ip 172.30.32.20 --network-alias core-mosquitto \
  --volume "${work}/mqtt:/mosquitto/config" docker.io/library/eclipse-mosquitto:2 >/dev/null
helper -d --name jkbms-supervisor --ip 172.30.32.21 --network-alias supervisor "${image}" /tests/supervisor.py >/dev/null
helper -d --name jkbms-converter --ip 172.30.32.22 --network-alias converter --env TZ=Europe/Paris \
  "${image}" /tests/simulator.py 0.0.0.0 4196 >/dev/null

since="$(date '+%Y-%m-%d %H:%M:%S')"
started=0
for mode in read_only changes; do
  [[ "${mode}" == read_only ]] && value=true || value=false
  cat >"${work}/data/options.json" <<JSON
{"read_only": ${value}, "update_interval": 1, "entity_language": "fr", "log_level": "info", "channels": [
  {"name": "One", "host": "converter", "port": 4196, "mode": "direct"},
  {"name": "Two", "host": "converter", "port": 4197, "mode": "direct"},
  {"host": "converter", "port": 4198, "mode": "bus"}]}
JSON
  started=$((started + 1))
  run -d --name jkbms-app --ip 172.30.32.30 --network-alias app "${confined[@]}" --read-only --cap-drop ALL \
    --env TZ=Europe/Paris --env SUPERVISOR_TOKEN=test-token --volume "${work}/data:/data" "${image}" >/dev/null
  sleep 2
  test "$("${engine}" inspect -f '{{.State.Running}}' jkbms-app)" = true
  helper --rm --ip 172.30.32.2 "${image}" /tests/visit.py "${mode}" "${started}"
  # anyone but the Ingress gateway is turned away
  helper --rm --ip 172.30.32.3 "${image}" -c \
    'import urllib.request, urllib.error
try: urllib.request.urlopen("http://app:8099/api/state")
except urllib.error.HTTPError as e: assert e.code == 403
else: raise SystemExit("a stranger was let in")'
  # what reached the broker
  "${engine}" exec jkbms-mqtt mosquitto_sub -u addons -P test-only -t 'jk_bms/#' -W 3 -v >"${work}/topics" || true
  grep -q '^jk_bms/status online$' "${work}/topics"
  grep -q '^jk_bms/jkbms_demo0000/runtime .*"state_of_charge"' "${work}/topics"
  if grep -q 123456 "${work}/topics"; then echo "a password went to MQTT"; exit 1; fi
  "${engine}" stop -t 20 jkbms-app >/dev/null
  test "$("${engine}" inspect -f '{{.State.ExitCode}}' jkbms-app)" = 0
  "${engine}" logs jkbms-app 2>&1 | tee "${work}/log" | grep -q 'app_stopping'
  if grep -vE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}[+-][0-9]{2}:[0-9]{2} \[JK BMS\] (INFO|WARNING): ' "${work}/log"; then
    echo "unexpected log line"; exit 1
  fi
  [[ "${mode}" == changes ]] || "${engine}" rm jkbms-app >/dev/null
done

if [[ -n "${profile}" ]]; then
  echo "What the profile denied to the app:"
  denied() {
    sudo journalctl -k --since "${since}" --no-pager | grep 'apparmor="DENIED"' | grep "profile=\"${profile}\""
  }
  if denied; then
    exit 1
  fi
  echo "nothing"
  # and it does confine: other files, writes, programs and kinds of network are refused
  forbidden() {
    if "${engine}" run --rm "${confined[@]}" --volume "${work}/data:/data" --entrypoint /usr/bin/python3 "${image}" -c "$1" 2>"${work}/refused"; then
      echo "the profile allowed: $1"; exit 1
    fi
    grep -q 'PermissionError' "${work}/refused" || { cat "${work}/refused"; exit 1; }
  }
  forbidden 'open("/etc/passwd")'
  forbidden 'open("/data/other", "w")'
  forbidden 'open("/tmp/x", "w")'
  forbidden 'open("/app/jk_bms/web.py", "a")'
  forbidden 'import os; os.execv("/bin/busybox", ["sh"])'
  forbidden 'import os; os.execv("/usr/bin/python3", ["python3"])'
  forbidden 'import socket; socket.socket(socket.AF_INET, socket.SOCK_RAW)'
  forbidden 'import socket; socket.socket(socket.AF_NETLINK, socket.SOCK_RAW)'
  forbidden 'import os; os.chown("/data", 1, 1)'
  # had the kernel log not been readable, "nothing" above would have meant nothing
  denied | grep 'name="/data/other"' >/dev/null || { echo "refusals are not in the kernel log"; exit 1; }
  echo "the profile confines the app"
fi
