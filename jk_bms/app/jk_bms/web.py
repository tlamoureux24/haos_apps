"""The page of the app, reachable only through Home Assistant."""

from __future__ import annotations

import json
import logging
import math
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from jkbms_native import changes as C
from jkbms_native import firmware as F
from jkbms_native import i18n
from jkbms_native.model import Battery, bank
from jkbms_native.monitor import POLL_EVERY

from . import PRODUCT, entities as E
from .hub import Hub, Operation, Refused, Seen
from .journal import CATEGORIES, Journal
from .texts import FRENCH

LOGGER = logging.getLogger("jk_bms")
PORT = 8099
INGRESS = ("172.30.32.2",)  # the only machine that may ask, says Home Assistant
STATIC = Path(__file__).parent / "static"
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/texts.js": ("texts.js", "text/javascript; charset=utf-8"),
         "/style.css": ("style.css", "text/css; charset=utf-8"), "/icon.png": ("icon.png", "image/png")}
LARGEST_JSON = 4096
FIRMWARE_KEPT = 900.0
ANSWER_WITHIN = 120.0
HEADERS = {
    "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'",
}


def finite(value):
    """JSON knows no NaN, and a board may send one."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    return [finite(v) for v in value] if isinstance(value, list | tuple) else value


def catalogue() -> dict:
    """Names, units and limits, in both languages: the same tables as the Linux application."""
    limits = {}
    for key, limit in C.EDITABLE.items():
        if isinstance(limit, C.Limits):
            limits[key] = {"kind": "switch" if limit is C.SWITCH else "number", "low": limit.low, "high": limit.high,
                           "decimals": limit.decimals}
        elif isinstance(limit, C.Text):
            limits[key] = {"kind": "text", "digits": limit.digits, "shortest": limit.shortest,
                           "longest": limit.longest}
        else:
            limits[key] = {"kind": "choice", "names": limit.names, "offered": limit.offered}
    return {
        "french": FRENCH, "readings": i18n.READINGS, "settings": i18n.SETTINGS, "naming": i18n.NAMING,
        "offsets": i18n.OFFSETS, "choices": i18n.CHOICES, "commands": i18n.COMMANDS, "events": i18n.EVENTS,
        "alarms": i18n.ALARMS, "warnings": i18n.WARNINGS, "battery_types": i18n.BATTERY_TYPES, "limits": limits,
        "chains": C.CHAINS, "secret": C.SECRET, "calibrations": E.CALIBRATIONS, "categories": CATEGORIES,
        "version": os.environ.get("BUILD_VERSION", "dev"),
    }


def shown(seen: Seen) -> dict:
    """A battery as the page needs it. The passwords are only said to exist."""
    b = seen.battery
    settings = {key: E.setting(b, key) for key, _, _ in E.setting_keys(b)}
    for key in C.SECRET:
        if key in settings:
            settings[key] = bool(settings[key])
    return {
        "id": seen.id, "name": seen.name, "address": b.address, "asked": b.asked, "fresh": b.fresh,
        "age": round(b.age()) if math.isfinite(b.age()) else None, "changeable": b.changeable and b.fresh,
        "locked": b.locked and b.locked.value, "unlocks_in": max(1, math.ceil(b.unlocks_at - time.monotonic())),
        "heating": C.heating_order(b.info.get("firmware")),
        "runtime": b.runtime, "info": {k: v for k, v in b.info.items() if k not in C.SECRET}, "settings": settings,
        "cells": b.cells, "average": b.cell_average, "spread": b.cell_spread, "temperatures": b.temperatures,
        "soc": b.soc, "to_charge": b.to_charge, "power": b.power, "alarms": b.alarm_bits, "warnings": b.warning_bits,
        "fully_charged": b.fully_charged,
    }


class Page:
    """What the requests share."""

    def __init__(self, hub: Hub, journal: Journal, mqtt_connected, allowed: tuple[str, ...] | None = INGRESS):
        self.hub, self.journal, self.mqtt_connected, self.allowed = hub, journal, mqtt_connected, allowed
        self._lock = threading.Lock()
        self._firmware: tuple[str, float, F.Firmware] | None = None
        self._flash: Operation | None = None

    def state(self) -> dict:
        seen = self.hub.batteries()
        total = bank([s.battery for s in seen]) if len(seen) > 1 and all(s.battery.fresh for s in seen) else None
        flash = self._flash
        return {
            "read_only": self.hub.settings.read_only, "mqtt": self.mqtt_connected(),
            "every": min(POLL_EVERY, self.hub.settings.update_interval),
            "channels": [{"name": c.name, "address": f"{c.host}:{c.port}", "bus": c.bus, "state": state.value}
                         for c, (state, _) in zip(self.hub.settings.channels, self.hub.states, strict=True)],
            "batteries": [shown(s) for s in seen],
            "bank": total and {"soc": total.soc, "remaining": total.remaining, "capacity": total.capacity,
                               "to_charge": total.to_charge, "current": total.current, "power": total.power,
                               "voltage": total.voltage},
            "flash": flash and {"battery": flash.battery, "sent": flash.sent, "total": flash.total,
                                "outcome": flash.outcome and flash.outcome.value,
                                "version": flash.request.firmware.version},
        }

    def _wait(self, operation: Operation) -> dict:
        if not operation.done.wait(ANSWER_WITHIN):
            return {"outcome": "unknown"}
        return {"outcome": operation.outcome.value}

    def change(self, asked: dict, who: str) -> dict:
        key, new = asked["key"], asked["new"]
        limits = C.EDITABLE[key]
        if isinstance(limits, C.Text) != isinstance(new, str) or isinstance(new, bool):
            raise ValueError(key)
        if isinstance(new, float) and not math.isfinite(new):
            raise ValueError(key)
        if isinstance(limits, C.Choice) or (isinstance(limits, C.Limits) and limits.decimals == 0):
            new = int(new)

        def make(battery: Battery) -> C.Change:
            now = E.setting(battery, key)
            # what the person was looking at; a password is never sent to the page
            return C.Change(battery.address, key, now if key in C.SECRET else asked.get("old"), new)
        return self._wait(self.hub.submit(asked["battery"], make, who))

    def command(self, asked: dict, who: str) -> dict:
        name, value = asked["name"], 1
        if name not in i18n.COMMANDS:
            raise ValueError(name)
        if name in E.CALIBRATIONS:
            _, low, high, _ = E.CALIBRATIONS[name]
            if not low <= asked["value"] <= high:
                raise ValueError(name)
            value = round(1000 * asked["value"])
        return self._wait(self.hub.submit(asked["battery"], lambda b: C.Command(b.address, name, value), who))

    def log(self, asked: dict, who: str) -> dict:
        operation = self.hub.submit(asked["battery"], lambda b: C.ReadLog(b.address), who)
        answer = self._wait(operation)
        if operation.log:
            answer |= {"records": [vars(r) for r in operation.log.records],
                       "events": [vars(e) for e in operation.log.events]}
        return answer

    def secret(self, asked: dict, who: str) -> dict:
        seen = self.hub.find(asked["battery"])
        if seen is None:
            raise Refused("unknown_battery")
        self.journal.record("security", "passwords_shown", battery=seen.name, by=who)
        return {key: seen.battery.info.get(key) for key in C.SECRET}

    def firmware(self, data: bytes, battery_id: str) -> dict:
        seen = self.hub.find(battery_id)
        if seen is None:
            raise Refused("unknown_battery")
        try:
            new = F.load(data)
        except F.FirmwareError:
            return {"valid": False}
        token = secrets.token_urlsafe(16)
        with self._lock:
            self._firmware = token, time.monotonic(), new
        info, settings = seen.battery.info, seen.battery.settings
        return {"valid": True, "loses_settings": C.loses_settings(settings | info, new.version), "token": token,
                "model": new.model, "version": new.version, "built": new.built,
                "objections": F.objections(new, info.get("model", ""), info.get("firmware", ""))}

    def flash(self, asked: dict, who: str) -> dict:
        with self._lock:
            kept, self._firmware = self._firmware, None
        if kept is None or not secrets.compare_digest(kept[0], str(asked["token"])) or (
                time.monotonic() - kept[1] > FIRMWARE_KEPT):
            raise Refused("firmware_gone")
        if asked.get("isolated") is not True:
            raise ValueError("isolated")
        force = asked.get("force") is True

        def make(battery: Battery) -> F.Flash:
            if not F.allowed(kept[2], battery.info.get("model", ""), battery.info.get("firmware", ""), force):
                raise Refused("unsuitable")
            return F.Flash(battery.address, kept[2], force)
        self._flash = self.hub.submit(asked["battery"], make, who)
        return {"outcome": None}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version = PRODUCT.replace(" ", ""), "", "HTTP/1.1"
    timeout = 60
    page: Page

    def log_message(self, format, *args) -> None:
        LOGGER.debug("HTTP %s", format % args)

    def _answer(self, status: int, body, kind: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(finite(body), ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for name, value in HEADERS.items():
            self.send_header(name, value)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status: int, reason: str) -> None:
        self.close_connection = True  # what was not read of the request would pass for the next one
        self._answer(status, {"error": reason})

    def _welcome(self) -> bool:
        if self.page.allowed is None or self.client_address[0] in self.page.allowed:
            return True
        self._error(403, "forbidden")
        return False

    def do_GET(self) -> None:
        if not self._welcome():
            return
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in FILES:
            name, kind = FILES[url.path]
            self._answer(200, (STATIC / name).read_bytes(), kind)
        elif url.path == "/health":
            self._answer(200, {"status": "ok"})
        elif url.path == "/api/catalogue":
            self._answer(200, catalogue())
        elif url.path == "/api/state":
            self._answer(200, self.page.state())
        elif url.path == "/api/activity":
            before = query.get("before", "")
            self._answer(200, self.page.journal.page(int(before) if before.isdecimal() else None,
                                                     query.get("category")))
        else:
            self._error(404, "not_found")

    def _body(self, largest: int) -> bytes | None:
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or int(length) > largest:
            self._error(413, "size")
            return None
        return self.rfile.read(int(length))

    def do_POST(self) -> None:
        if not self._welcome():
            return
        # No page of another site can add this header: it is what tells our own page from a trap.
        if self.headers.get("X-Requested-With") != "jk-bms":
            self._error(403, "forbidden")
            return
        url = urlsplit(self.path)
        who = (self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name")
               or "Home Assistant")[:60]
        try:
            if url.path == "/api/firmware":
                data = self._body(F.LARGEST)
                if data is not None:
                    self._answer(200, self.page.firmware(data, parse_qs(url.query).get("battery", [""])[0]))
                return
            action = {"/api/change": self.page.change, "/api/command": self.page.command, "/api/log": self.page.log,
                      "/api/passwords": self.page.secret, "/api/flash": self.page.flash}.get(url.path)
            if action is None:
                self._error(404, "not_found")
                return
            data = self._body(LARGEST_JSON)
            if data is not None:
                self._answer(200, action(json.loads(data), who))
        except Refused as exc:
            self._error(409, exc.args[0])
        except (ValueError, KeyError, TypeError, AttributeError):
            self._error(400, "invalid")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        """The watchdog of Home Assistant hangs up without reading the answer: nothing to report."""
        if isinstance(sys.exception(), (ConnectionError, TimeoutError)):
            LOGGER.debug("HTTP connection closed by %s", client_address[0])
        else:
            LOGGER.exception("A request to the page failed")


def serve(page: Page, address: str = "0.0.0.0", port: int = PORT) -> Server:
    server = Server((address, port), type("BoundHandler", (Handler,), {"page": page}))
    threading.Thread(target=server.serve_forever, name="web", daemon=True).start()
    return server
