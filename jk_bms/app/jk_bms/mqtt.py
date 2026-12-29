"""The batteries as Home Assistant devices, through MQTT discovery."""

from __future__ import annotations

import json
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

import paho.mqtt.client as paho

from jkbms_native import changes as C
from jkbms_native import i18n
from jkbms_native.model import Battery, bank

from . import PRODUCT, entities as E
from .hub import Hub, Refused, Seen
from .journal import Journal
from .settings import Settings
from .texts import tr

LOGGER = logging.getLogger("jk_bms")
ROOT, PREFIX, BIRTH = "jk_bms", "homeassistant", "homeassistant/status"
BANK = "jkbms_bank"
URL = "https://github.com/tlamoureux24/haos_apps/tree/main/jk_bms"
ONLINE, OFFLINE = "online", "offline"
RETRY, TICK = 15.0, 0.5


@dataclass(frozen=True)
class Broker:
    host: str
    port: int
    username: str
    password: str
    ssl: bool = False

    def __repr__(self) -> str:  # never the password, wherever this is written
        return f"Broker({self.host}:{self.port})"


def broker_from_supervisor() -> Broker:
    """The broker Home Assistant declares: nothing to type, nothing to store."""
    request = urllib.request.Request("http://supervisor/services/mqtt", headers={
        "Authorization": f"Bearer {os.environ.get('SUPERVISOR_TOKEN', '')}"})
    with urllib.request.urlopen(request, timeout=10) as answer:
        data = json.load(answer)["data"]
    return Broker(data["host"], int(data["port"]), data.get("username") or "", data.get("password") or "",
                  bool(data.get("ssl")))


def _client() -> paho.Client:
    if hasattr(paho, "CallbackAPIVersion"):  # paho 2, when Alpine moves to it
        return paho.Client(paho.CallbackAPIVersion.VERSION1, client_id="jk_bms_app")
    return paho.Client(client_id="jk_bms_app")


def parse(key: str, payload: str, battery: Battery, language: str) -> float | str:
    """What Home Assistant sent for a setting, as the BMS counts it; ValueError if it makes no sense."""
    limits = C.EDITABLE[key]
    if limits is C.SWITCH:
        return {E.ON: 1, E.OFF: 0}[payload] if payload in (E.ON, E.OFF) else _nonsense(payload)
    if isinstance(limits, C.Text):
        return payload
    if isinstance(limits, C.Choice):
        for value in range(128):
            if E.option(limits.names, value, language) == payload:
                return value if payload in E.options(key, battery, language) else _nonsense(payload)
        return _nonsense(payload)
    value = round(float(payload), limits.decimals)
    if not limits.low <= value <= limits.high:
        return _nonsense(payload)
    return int(value) if limits.decimals == 0 else value


def _nonsense(payload: str):
    raise ValueError(payload[:40])


class Publisher:
    def __init__(self, settings: Settings, hub: Hub, journal: Journal,
                 find_broker: Callable[[], Broker] = broker_from_supervisor):
        self._settings, self._hub, self._journal, self._find_broker = settings, hub, journal, find_broker
        self._language = settings.entity_language
        self._stop = threading.Event()
        self._client: paho.Client | None = None
        self.connected = False
        self._refused = threading.Event()
        self._told_lost = False
        self._announce_at: float | None = None
        self._sent: dict[str, str] = {}  # topic: last payload, so that nothing is repeated
        self._announced: dict[str, dict[str, dict]] = {}  # device: its components in the last discovery
        self._runtime_at: dict[str, tuple] = {}  # when, and which reading
        self._urgent: dict[str, tuple] = {}
        self._finished = 0
        self._thread = threading.Thread(target=self._run, name="mqtt", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(5)

    # -- connection ---------------------------------------------------------------

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                broker = self._find_broker()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self._lost(f"no broker given by Home Assistant ({type(exc).__name__})")
                self._stop.wait(RETRY)
                continue
            try:
                self._session(broker)
            except OSError as exc:
                self._lost(f"{broker!r}: {type(exc).__name__}")
                self._stop.wait(RETRY)
            except Exception:  # a reading we did not expect must not end the publishing for good
                LOGGER.exception("Publishing to MQTT failed, starting again")
                self._stop.wait(RETRY)

    def _lost(self, reason: str) -> None:
        if not self._told_lost:
            self._told_lost = True
            self._journal.record("app", "mqtt_lost", "warning", reason=reason)

    def _session(self, broker: Broker) -> None:
        client = self._client = _client()
        if broker.username:
            client.username_pw_set(broker.username, broker.password)
        if broker.ssl:
            client.tls_set()
        client.will_set(f"{ROOT}/status", OFFLINE, qos=1, retain=True)
        client.on_connect, client.on_disconnect = self._on_connect, self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(1, 30)
        self._refused.clear()
        client.connect(broker.host, broker.port, keepalive=30)
        client.loop_start()
        try:
            while not self._stop.wait(TICK):
                if self._refused.is_set():  # the password may have changed: ask for it again
                    self._stop.wait(RETRY)
                    return
                if self.connected:
                    self._tick()
            if self.connected:
                client.publish(f"{ROOT}/status", OFFLINE, qos=1, retain=True).wait_for_publish(2)
        finally:
            client.disconnect()
            client.loop_stop()
            self.connected = False

    def _on_connect(self, client, _data, _flags, code, *_) -> None:
        if code:
            self._lost(f"connection refused by the broker (code {code})")
            self._refused.set()
            return
        client.subscribe([(BIRTH, 1)])
        if not self._settings.read_only:
            client.subscribe([(f"{ROOT}/+/set/+", 1), (f"{ROOT}/+/command/+", 1)])
        self._announce_at = time.monotonic()
        self.connected, self._told_lost = True, False
        self._journal.record("app", "mqtt_connected")

    def _on_disconnect(self, _client, _data, code, *_) -> None:
        was, self.connected = self.connected, False
        if was and code and not self._stop.is_set():
            self._lost("connection lost")

    # -- publishing -----------------------------------------------------------------

    def _publish(self, topic: str, payload, retain: bool = True) -> None:
        text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, allow_nan=False)
        if self._sent.get(topic) != text:
            self._client.publish(topic, text, qos=1, retain=retain)
            self._sent[topic] = text

    def _tick(self) -> None:
        now = time.monotonic()
        if self._announce_at is not None and now >= self._announce_at:
            self._announce_at = None
            self._sent.clear()
            self._announced.clear()
            self._runtime_at.clear()
        if self._finished != self._hub.finished:  # a control may show what was refused: say the value again
            self._finished = self._hub.finished
            self._sent = {t: p for t, p in self._sent.items() if not t.endswith(f"/{E.SETTINGS}")}
        self._publish(f"{ROOT}/status", ONLINE)
        seen = self._hub.batteries()
        for one in seen:
            self._battery(one, now)
        self._bank(seen, now)
        for device in [d for d in self._announced if d.startswith("jkbms_bus_") and d not in {s.id for s in seen}]:
            self._forget(device)  # it has since said who it is, on its own channel

    def _battery(self, seen: Seen, now: float) -> None:
        b = seen.battery
        if not b.settings or (b.asked and not b.info):
            return  # not everything was read yet
        found = E.entities(b, self._settings.read_only, self._language)
        self._announce(seen, found)
        self._publish(f"{ROOT}/{seen.id}/availability", ONLINE if b.fresh else OFFLINE)
        states = E.states(found, b)
        self._publish(f"{ROOT}/{seen.id}/{E.SETTINGS}", states[E.SETTINGS])
        urgent = tuple(b.get(k) for k in ("alarms", "warnings", "charge_on", "discharge_on"))
        if self._due(seen.id, now, b.updated) or self._urgent.get(seen.id) != urgent:
            self._runtime_at[seen.id], self._urgent[seen.id] = (now, b.updated), urgent
            self._publish(f"{ROOT}/{seen.id}/{E.RUNTIME}", states[E.RUNTIME])

    def _due(self, device: str, now: float, reading) -> bool:
        """Only a new reading counts: sending the same one again would put off the next."""
        at, sent = self._runtime_at.get(device, (float("-inf"), None))
        return reading != sent and now - at >= self._settings.update_interval - TICK / 2

    def _announce(self, seen: Seen, found: list[E.Entity]) -> None:
        b, base = seen.battery, f"{ROOT}/{seen.id}"
        both = [{"topic": f"{ROOT}/status"}, {"topic": f"{base}/availability"}]
        components: dict[str, dict] = {}
        for entity in found:
            name = tr(self._language, entity.name, **entity.numbers)
            config = {"platform": entity.platform, "name": name, "unique_id": f"{seen.id}_{entity.key}",
                      "default_entity_id": f"{entity.platform}.{E.slug(seen.name)}_{entity.object_id}", **entity.extra}
            if entity.value is not None:
                config["state_topic"] = f"{base}/{entity.topic}"
                config["value_template"] = f"{{{{ value_json.get('{entity.key}') }}}}"
            if entity.command:
                config["command_topic"] = f"{base}/{entity.command}"
            components[entity.component] = config
        components["connected_binary_sensor"] = {
            "platform": "binary_sensor", "name": tr(self._language, "Connected"), "unique_id": f"{seen.id}_connected",
            "default_entity_id": f"binary_sensor.{E.slug(seen.name)}_connected", "device_class": "connectivity",
            "entity_category": "diagnostic", "state_topic": f"{base}/availability", "payload_on": ONLINE,
            "payload_off": OFFLINE, "availability": both[:1]}
        info = {"model": b.info.get("model"), "serial_number": b.info.get("serial"),
                "sw_version": b.info.get("firmware"), "hw_version": b.info.get("hardware")}
        device = {"identifiers": [seen.id], "name": seen.name, "manufacturer": "JK BMS",
                  **{k: v for k, v in info.items() if v}}
        self._discover(seen.id, device, components, both)

    def _discover(self, device_id: str, device: dict, components: dict[str, dict], availability: list[dict]) -> None:
        topic = f"{PREFIX}/device/{device_id}/config"
        before = self._announced.get(device_id)
        # What was announced once stays, even if a reading is missing now: Home Assistant would lose the names
        # and rooms given to an entity that goes and comes back.
        components = (before or {}) | components
        message = {"device": device, "origin": {"name": PRODUCT, "support_url": URL,
                                                "sw_version": os.environ.get("BUILD_VERSION", "dev")},
                   "availability": availability, "availability_mode": "all", "components": components}
        if self._sent.get(topic) == json.dumps(message, ensure_ascii=False, allow_nan=False):
            return
        if before is None and device_id != BANK:
            # The read only switch may have been turned since: a component goes away only when named so.
            gone = {c: {"platform": p} for c, p in E.of_other_mode(self._settings.read_only).items()}
            self._publish(topic, message | {"components": components | gone}, retain=False)
        self._publish(topic, message, retain=False)
        self._announced[device_id] = components

    def _forget(self, device_id: str) -> None:
        self._announced.pop(device_id, None)
        for topic in (f"{PREFIX}/device/{device_id}/config", *(
                f"{ROOT}/{device_id}/{end}" for end in ("availability", E.RUNTIME, E.SETTINGS))):
            self._sent.pop(topic, None)
            self._client.publish(topic, "", qos=1, retain=True)

    def _bank(self, seen: list[Seen], now: float) -> None:
        if len(seen) < 2:
            return
        base = f"{ROOT}/{BANK}"
        components = {}
        for key, name, _, extra in E.bank_entities():
            components[key] = {"platform": "sensor", "name": tr(self._language, name), "unique_id": f"{BANK}_{key}",
                               "default_entity_id": f"sensor.jk_bms_bank_{key}", "state_topic": f"{base}/runtime",
                               "value_template": f"{{{{ value_json.{key} }}}}", **extra}
        self._discover(BANK, {"identifiers": [BANK], "name": f"JK BMS – {tr(self._language, 'All batteries')}",
                              "manufacturer": "JK BMS"}, components,
                       [{"topic": f"{ROOT}/status"}, {"topic": f"{base}/availability"}])
        total = bank([s.battery for s in seen]) if all(s.battery.fresh for s in seen) else None
        self._publish(f"{base}/availability", ONLINE if total else OFFLINE)
        reading = tuple(s.battery.updated for s in seen)
        if total and self._due(BANK, now, reading):
            self._runtime_at[BANK] = (now, reading)
            self._publish(f"{base}/runtime", {key: value(total) for key, _, value, _ in E.bank_entities()})

    # -- what Home Assistant asks for -----------------------------------------------

    def _on_message(self, _client, _data, message) -> None:
        payload = message.payload.decode("utf-8", "replace")
        if message.topic == BIRTH:
            if payload == ONLINE and not message.retain:  # it has just started: let it breathe, then tell it all
                self._announce_at = time.monotonic() + random.uniform(1, 4)
            return
        if message.retain:
            return  # an old order kept by the broker is not an order
        parts = message.topic.split("/")
        if len(parts) != 4:
            return
        _, device, kind, name = parts
        try:
            self._hub.submit(device, lambda battery: self._request(battery, kind, name, payload), "MQTT")
        except Refused as exc:
            self._refuse(device, kind, name, exc.args[0])
        except (ValueError, KeyError):
            self._refuse(device, kind, name, "invalid")

    def _refuse(self, device: str, kind: str, name: str, reason: str) -> None:
        self._hub.finished += 1  # so that the control goes back to the real value
        if reason == "read_only":
            return  # the hub has already noted it
        seen = self._hub.find(device)
        details = {"key": name} if kind == "set" and name in C.EDITABLE else (
            {"command": name} if name in i18n.COMMANDS else {})
        self._journal.record("change", "refused", "warning", seen.name if seen else "", reason=reason, by="MQTT",
                             **details)

    def _request(self, battery: Battery, kind: str, name: str, payload: str) -> C.Change | C.Command:
        if kind == "set":
            if name in C.SECRET:
                raise ValueError(name)
            return C.Change(battery.address, name, E.setting(battery, name),
                            parse(name, payload, battery, self._language))
        if name not in i18n.COMMANDS:
            raise ValueError(name)
        if name in E.CALIBRATIONS:
            _, low, high, _ = E.CALIBRATIONS[name]
            if not low <= float(payload) <= high:
                raise ValueError(name)
            return C.Command(battery.address, name, round(1000 * float(payload)))
        if payload != "PRESS":
            raise ValueError(name)
        return C.Command(battery.address, name)
