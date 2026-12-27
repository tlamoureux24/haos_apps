"""Uses the app the way Home Assistant does, from the address of the Ingress gateway. For the smoke test."""

import json
import socket
import struct
import sys
import time
import urllib.error
import urllib.request

APP = "http://app:8099"


def ask(path, body=None):
    data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
    request = urllib.request.Request(APP + path, data, {"X-Requested-With": "jk-bms", "X-Remote-User-Name": "ci"})
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            raw = answer.read()
            return answer.status, json.loads(raw) if path.startswith(("/api", "/health")) else raw
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def until(condition):
    end = time.monotonic() + 60
    while time.monotonic() < end:
        try:
            if found := condition():
                return found
        except OSError:
            pass
        time.sleep(0.5)
    sys.exit("the app never got ready")


read_only = sys.argv[1] == "read_only"
state = until(lambda: (s := ask("/api/state")[1])["mqtt"] and len(s["batteries"]) == 2
              and all(b["changeable"] for b in s["batteries"]) and s)
assert state["read_only"] is read_only
battery = state["batteries"][0]
for path in ("/", "/app.js", "/texts.js", "/style.css", "/icon.png", "/api/catalogue", "/health"):
    assert ask(path)[0] == 200, path
# the watchdog hangs up without reading the answer: the log checked afterwards must not show it
for _ in range(3):
    with socket.create_connection(("app", 8099)) as watchdog:
        watchdog.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        watchdog.sendall(b"GET /health HTTP/1.1\r\nHost: app\r\n\r\n")
        watchdog.recv(1)
now = battery["settings"]["charge_ocp"]
change = ask("/api/change", {"battery": battery["id"], "key": "charge_ocp", "old": now, "new": now - 1})
command = ask("/api/command", {"battery": battery["id"], "name": "set_clock"})
if read_only:
    assert change == command == (409, {"error": "read_only"}), (change, command)
else:
    assert change == command == (200, {"outcome": "done"}), (change, command)
log = ask("/api/log", {"battery": battery["id"]})
assert log[1]["outcome"] == "done" and log[1]["records"], log
assert ask("/api/firmware?battery=" + battery["id"], bytes(400_000))[1] == {"valid": False}
events = [e["event"] for e in ask("/api/activity")[1]["entries"]]
assert events.count("app_started") == int(sys.argv[2]), events
print("the app answers as it should,", sys.argv[1])
