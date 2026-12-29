"""The app against simulated boards. Run inside the built image, which has the MQTT library."""

from __future__ import annotations

import contextlib
import http.client
import io
import itertools
import json
import logging
import re
import socket
import struct
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import simulator  # noqa: E402  (it puts the app on the path)

from jk_bms import entities as E, links, mqtt, settings as S, web  # noqa: E402
from jk_bms.hub import Hub, Refused  # noqa: E402
from jk_bms.journal import Journal  # noqa: E402
from jk_bms.texts import FRENCH  # noqa: E402
from jkbms_native import changes as C, i18n, protocol as P  # noqa: E402
from jkbms_native.model import Battery  # noqa: E402

SECRETS = ("1234", "123456")
STATIC = Path(web.__file__).parent / "static"
logging.disable(logging.CRITICAL)


def until(condition, seconds: float = 15.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := condition():
            return found
        time.sleep(0.02)
    raise AssertionError("this never happened")


class Installation(unittest.TestCase):
    read_only, kinds = False, ("direct", "direct", "bus")

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "jk_bms.db"
        self.journal = Journal(self.path)
        self.converters = simulator.installation(every=0.5)
        wanted = zip(self.converters, ("direct", "direct", "bus"), ("JK 304Ah", "JK 310Ah", ""), strict=True)
        self.settings = S.parse({"read_only": self.read_only, "entity_language": "fr", "channels": [
            {"host": "127.0.0.1", "port": c.port, "mode": mode, "name": name}
            for c, mode, name in wanted if mode in self.kinds]})
        self.hub = Hub(self.settings, self.journal, quiet_before_asking=0.3, poll_every=0.1)
        self.hub.start()

    def tearDown(self):
        self.hub.stop()
        for converter in self.converters:
            converter.close()
        self.journal.close()
        self.folder.cleanup()

    def ready(self):
        def both():
            seen = self.hub.batteries()
            return seen if len(seen) == 2 and all(s.battery.changeable and s.battery.settings for s in seen) else None
        return until(both)

    def writes(self) -> list[bytes]:
        return [m for c in self.converters for m in c.board.sent if m[1] != 3]

    def events(self) -> list[dict]:
        return self.journal.page()["entries"]


class ReadOnly(Installation):
    read_only = True

    def test_reads_everything_and_writes_nothing(self):
        first, second = self.ready()
        self.assertEqual([first.id, second.id], ["jkbms_demo0000", "jkbms_demo0001"])
        self.assertEqual([first.name, second.name], ["JK 304Ah", "JK 310Ah"])
        for make in (lambda b: C.Change(b.address, "charge_enabled", 1, 0), lambda b: C.Command(b.address, "power_off"),
                     lambda b: C.Change(b.address, "settings_password", "123456", "secret9")):
            with self.assertRaisesRegex(Refused, "read_only"):
                self.hub.submit(first.id, make, "test")
        # and if a mistake in the app went round that refusal, the link still says no
        self.hub._monitors[0].request(C.Change(0, "charge_enabled", 1, 0))
        time.sleep(1)
        self.assertEqual(self.writes(), [])
        self.assertIn("refused_read_only", [e["event"] for e in self.events()])
        self.assertNotIn("secret9", json.dumps(self.events()))

    def test_the_log_can_be_read(self):
        first, _ = self.ready()
        operation = self.hub.submit(first.id, lambda b: C.ReadLog(b.address), "test")
        self.assertTrue(operation.done.wait(20))
        self.assertEqual((operation.outcome, len(operation.log.records)), (C.Outcome.DONE, 14))
        self.assertTrue(all(links.only_reads(m) for m in self.writes()))


class Changes(Installation):
    def test_a_change_and_its_journal(self):
        first, _ = self.ready()
        operation = self.hub.submit(first.id, lambda b: C.Change(b.address, "charge_ocp", 150, 120.5), "Someone")
        self.assertTrue(operation.done.wait(10))
        self.assertEqual(operation.outcome, C.Outcome.DONE)
        until(lambda: self.hub.find(first.id).battery.settings["charge_ocp"] == 120.5)
        entry = next(e for e in self.events() if e["event"] == "setting_changed")
        self.assertEqual(entry["details"], {"outcome": "done", "by": "Someone", "key": "charge_ocp", "old": 150,
                                            "new": 120.5})

    def test_nothing_ever_goes_out_on_the_bus(self):
        self.ready()
        time.sleep(1)
        self.assertEqual(self.converters[2].received, b"")

    def test_the_bus_takes_over_without_a_new_device(self):
        first, _ = self.ready()
        self.converters[0].close()
        self.converters[0] = simulator.Converter(simulator.DemoLink([simulator.packs()[0]]))  # only for tearDown
        seen = until(lambda: next((s for s in self.hub.batteries() if s.id == first.id and not s.battery.asked), None),
                     20)
        self.assertEqual((seen.name, seen.battery.info["model"]), ("JK 304Ah", "DEMO-16S200A"))
        kept = self.journal.recall("batteries", {})[first.id]  # so that it is the same after a restart
        self.assertEqual(kept["info"], {k: v for k, v in first.battery.info.items()
                                        if k not in ("total_runtime", *C.SECRET)})
        self.assertFalse(any(secret in self.path.read_bytes().decode("latin-1") for secret in ("123456",)))
        with self.assertRaisesRegex(Refused, "bus"):
            self.hub.submit(first.id, lambda b: C.Command(b.address, "set_clock"), "test")


class BusOnly(Installation):
    kinds = ("bus",)

    def test_batteries_of_a_bus(self):
        seen = until(lambda: len(self.hub.batteries()) == 2 and self.hub.batteries())
        self.assertEqual([s.id for s in seen], ["jkbms_bus_0", "jkbms_bus_1"])
        found = until(lambda: self.hub.batteries()[0].battery.settings and self.hub.batteries()[0])
        keys = {e.key for e in E.entities(found.battery, True, "en")}
        self.assertNotIn("bluetooth_name", keys)
        self.assertIn("cell_ovp", keys)
        self.assertEqual(self.converters[2].received, b"")


class Guard(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.link = types.SimpleNamespace(write=self.sent.append, read_available=lambda: b"", close=lambda: None)

    def test_read_only_lets_no_write_through(self):
        guarded = links.GuardedLink(self.link, bus=False, read_only=True)
        everything = [P.write_request(0, table, start, bytes(size)) for table, spans in P.WRITE_LENGTHS.items()
                      for start, size in spans.items()]
        everything += [P.command_request(a, name) for name in P.COMMANDS for a in (0, 1)
                       if name not in ("read_records", "read_events")]
        everything += [P.command_request(0, "read_events", 2), b"", b"\x01", b"\x00\x03", b"\x01" + bytes(131),
                       P.read_request(0, P.INFO, 0, 8) + b"\x00"]
        for message in everything:
            with self.assertRaises(links.Forbidden):
                guarded.write(message)
        self.assertEqual(self.sent, [])
        allowed = [P.read_request(1, P.RUNTIME, 0, 0x8A), P.command_request(1, "read_records")]
        for message in allowed:
            guarded.write(message)
        self.assertEqual(self.sent, allowed)

    def test_the_bus_lets_nothing_through(self):
        for read_only in (True, False):
            with self.assertRaises(links.Forbidden):
                links.GuardedLink(self.link, bus=True, read_only=read_only).write(P.read_request(0, P.INFO, 0, 8))
        self.assertEqual(self.sent, [])


class Options(unittest.TestCase):
    def test_read_only_unless_said_otherwise(self):
        for options in ({}, {"read_only": None}, {"read_only": "false"}, {"read_only": 0}, {"read_only": True}):
            self.assertTrue(S.parse(options).read_only)
        self.assertFalse(S.parse({"read_only": False}).read_only)

    def test_wrong_channels(self):
        good = {"host": "192.0.2.22", "port": 4196, "mode": "direct"}
        for channels in ([good | {"host": "a/b"}], [good | {"port": 0}], [good | {"mode": "auto"}], [good, good]):
            with self.assertRaises(S.SettingsError):
                S.parse({"channels": channels})


def full_battery() -> Battery:
    tables = simulator.packs()[0].tables()
    return Battery(0, tables[P.RUNTIME] | {"alarms": 0, "warnings": 0}, tables[P.SETTINGS], tables[P.INFO], asked=True, updated=time.monotonic())


class Entities(unittest.TestCase):
    def test_every_reading_and_setting_has_one(self):
        for read_only in (True, False):
            found = E.entities(full_battery(), read_only, "en")
            keys = {e.key for e in found}
            wanted = {row[0] for row in i18n.READINGS + i18n.SETTINGS + i18n.NAMING} - set(C.SECRET)
            wanted -= set(P.NOT_IN_REPLIES) if read_only else set()
            self.assertEqual(wanted - keys, set())
            self.assertEqual({f"cell_voltage_{n}" for n in range(1, 17)} - keys, set())
            self.assertEqual(set(i18n.COMMANDS) & keys, set() if read_only else set(i18n.COMMANDS))
            self.assertEqual({e.platform for e in found} - {"sensor", "binary_sensor"},
                             set() if read_only else {"number", "switch", "select", "text", "button"})
            for what in ("component", "key"):
                self.assertEqual(len({getattr(e, what) for e in found}), len(found))
            ids = [(e.platform, e.object_id) for e in found]
            self.assertEqual(sorted(i for i in set(ids) if ids.count(i) > 1), [])

    def test_rules_of_home_assistant(self):
        for read_only in (True, False):
            for e in E.entities(full_battery(), read_only, "fr"):
                self.assertRegex(e.component, r"^[a-zA-Z0-9_-]+$")
                self.assertRegex(e.object_id, r"^[a-z0-9_]+$")
                if e.platform in ("sensor", "binary_sensor"):
                    self.assertNotEqual(e.extra.get("entity_category"), "config")
                if e.extra.get("device_class") in ("enum", "timestamp"):
                    self.assertFalse({"state_class", "unit_of_measurement"} & set(e.extra))
                if e.platform == "number":
                    self.assertGreaterEqual(e.extra["step"], 0.001)

    def test_dangerous_buttons_are_not_enabled(self):
        for e in E.entities(full_battery(), False, "en"):
            if e.key in E.DANGEROUS:
                self.assertIs(e.extra["enabled_by_default"], False, e.key)

    def test_states_match_what_is_offered(self):
        b = full_battery()
        found = E.entities(b, False, "fr")
        states = E.states(found, b)
        json.dumps(states, allow_nan=False)
        for e in found:
            if e.platform == "select":
                self.assertIn(states[E.SETTINGS][e.key], e.extra["options"])
                back = mqtt.parse(e.key, states[E.SETTINGS][e.key], b, "fr")
                self.assertEqual(back, E.setting(b, e.key))
        self.assertEqual(states[E.RUNTIME]["cell_resistance_1"], round(1000 * b.get("wire_resistances")[0]))
        self.assertEqual(states[E.RUNTIME]["alarms"], "Aucune alarme")

    def test_nothing_secret(self):
        b = full_battery()
        b.info["settings_password"] = "do-not-tell"
        b.info["bluetooth_password"] = "nor-this-one"
        for read_only in (True, False):
            found = E.entities(b, read_only, "en")
            text = json.dumps(E.states(found, b)) + json.dumps([e.extra for e in found])
            self.assertNotIn("do-not-tell", text)
            self.assertNotIn("nor-this-one", text)

    def test_nonsense_from_mqtt(self):
        b = full_battery()
        for key, payload in (("charge_ocp", "nan"), ("charge_ocp", "9999"), ("charge_enabled", "1"),
                             ("can_protocol", "4"), ("charge_ocp", ""), ("cell_ovp", "4,1")):
            with self.assertRaises(ValueError):
                mqtt.parse(key, payload, b, "en")


class Orders(Installation):
    """What Home Assistant sends."""

    def order(self, topic: str, payload: str, retain: bool = False) -> None:
        self.publisher._on_message(None, None, types.SimpleNamespace(topic=topic, payload=payload.encode(),
                                                                     retain=retain))

    def test_orders(self):
        first, _ = self.ready()
        self.publisher = mqtt.Publisher(self.settings, self.hub, self.journal)
        self.order(f"jk_bms/{first.id}/set/charge_ocp", "140")
        until(lambda: self.hub.find(first.id).battery.settings["charge_ocp"] == 140)
        self.order(f"jk_bms/{first.id}/command/set_clock", "PRESS")
        until(lambda: self.converters[0].board.packs[0].commands == [("set_clock", self._clock())])
        before = len(self.writes())
        for topic, payload, retain in (
            ("set/charge_ocp", "100", True), ("set/settings_password", "hacked1", False), ("set/nothing", "1", False),
            ("command/power_off", "ON", False), ("command/update", "PRESS", False), ("command/read_log", "PRESS", False),
            ("command/calibrate_voltage", "5000", False), ("set/cell_ovp", "nan", False),
        ):
            self.order(f"jk_bms/{first.id}/{topic}", payload, retain)
        self.order("jk_bms/unknown/set/charge_ocp", "100")
        time.sleep(0.5)
        self.assertEqual(len(self.writes()), before)
        self.assertNotIn("hacked1", json.dumps(self.events()))

    def _clock(self) -> int:
        return self.converters[0].board.packs[0].commands[0][1] if self.converters[0].board.packs[0].commands else 0


class Announcing(unittest.TestCase):
    """Discovery messages, seen from the broker."""

    def publish(self, read_only: bool, steps: int = 1):
        sent = []
        hub = types.SimpleNamespace(finished=0)
        b = full_battery()
        seen = types.SimpleNamespace(id="jkbms_x", name="JK 304Ah", battery=b)
        other = types.SimpleNamespace(id="jkbms_y", name="JK 310Ah", battery=b)
        hub.batteries = lambda: [seen, other]
        publisher = mqtt.Publisher(S.parse({"read_only": read_only}), hub, None)
        publisher._client = types.SimpleNamespace(publish=lambda t, p, qos, retain: sent.append((t, p, retain)))
        for _ in range(steps):
            publisher._tick()
        return sent

    def test_the_interval(self):
        """Each battery is read as often as asked, and every reading is sent."""
        for asked, wanted in ((1, 1), (5, 2), (60, 2)):
            hub = Hub(S.parse({"update_interval": asked, "channels": [{"host": "127.0.0.1", "port": 1, "mode": "direct"}]}),
                      types.SimpleNamespace(recall=lambda *_: {}))
            self.assertEqual([m.poll_every for m in hub._monitors], [wanted])
        b, sent, clock = full_battery(), [], types.SimpleNamespace(monotonic=lambda: clock.now, now=0.0)
        seen = types.SimpleNamespace(id="jkbms_x", name="JK 304Ah", battery=b)
        publisher = mqtt.Publisher(S.parse({"update_interval": 1}),
                                   types.SimpleNamespace(finished=0, batteries=lambda: [seen]), None)
        publisher._client = types.SimpleNamespace(
            publish=lambda t, p, qos, retain: t.endswith("/runtime") and sent.append(clock.now))
        original, mqtt.time = mqtt.time, clock
        try:
            for step in range(6000):  # a minute, by hundredths of a second: read every 1.03 s, looked at every 0.51 s
                clock.now = step / 100
                if step % 103 == 0:
                    b.runtime["voltage"], b.updated = 50 + step / 1000, clock.now + 1000
                if step % 51 == 0:
                    publisher._tick()
        finally:
            mqtt.time = original
        self.assertGreaterEqual(len(sent), 58)
        self.assertLess(max(q - p for p, q in itertools.pairwise(sent)), 1.6)

    def test_the_other_mode_is_forgotten(self):
        for read_only in (True, False):
            sent = self.publish(read_only)
            first, last = (json.loads(p) for t, p, _ in sent if t == "homeassistant/device/jkbms_x/config")
            gone = {k for k, c in first["components"].items() if len(c) == 1}
            self.assertEqual(gone & set(last["components"]), set())
            self.assertIn("charge_ocp_number" if read_only else "charge_ocp_sensor", gone)
            self.assertNotIn("cell_voltage_17_sensor", gone)
            self.assertIn("charge_ocp_sensor" if read_only else "charge_ocp_number", last["components"])
            self.assertEqual("command_topic" in json.dumps(last), not read_only)

    def test_nothing_is_repeated(self):
        once, twice = self.publish(True), self.publish(True, steps=2)
        self.assertEqual(len(once), len(twice))
        self.assertTrue(all(retain is (not topic.startswith("homeassistant/")) for topic, _, retain in once))

    def test_an_entity_never_goes_and_comes_back(self):
        sent = self.publish(True)  # a board with five probes, whose last one is for a while as warm as the MOS
        del sent[:]
        b = full_battery()
        b.runtime |= {"temp_mos": 20.0, "temp_5": 21.0}
        seen = [types.SimpleNamespace(id="jkbms_x", name="JK 304Ah", battery=b)]
        publisher = mqtt.Publisher(S.parse({}), types.SimpleNamespace(finished=0, batteries=lambda: seen), None)
        publisher._client = types.SimpleNamespace(publish=lambda t, p, qos, retain: sent.append((t, p, retain)))
        publisher._tick()
        self.assertIn("temperature_sensor_5_sensor", publisher._announced["jkbms_x"])
        del sent[:]
        b.runtime["temp_5"] = 20.0
        publisher._tick()
        self.assertEqual([t for t, _, _ in sent if t.startswith("homeassistant/")], [])

    def test_the_total(self):
        runtime = next(json.loads(p) for t, p, _ in self.publish(True) if t == "jk_bms/jkbms_bank/runtime")
        self.assertEqual(runtime["total_battery_capacity"], 608)


class Web(Installation):
    allowed: tuple | None = ("127.0.0.1",)

    def setUp(self):
        super().setUp()
        self.server = web.serve(web.Page(self.hub, self.journal, lambda: True, self.allowed), "127.0.0.1", 0)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def ask(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        data = body if isinstance(body, bytes | None) else json.dumps(body).encode()
        connection.request(method, path, data, {"X-Requested-With": "jk-bms", "X-Remote-User-Name": "Someone"}
                           if headers is None else headers)
        answer = connection.getresponse()
        raw = answer.read()
        connection.close()
        return answer.status, raw, answer.headers

    def test_page(self):
        first, _ = self.ready()
        for path in ("/", "/app.js", "/texts.js", "/style.css", "/icon.png", "/health", "/api/catalogue"):
            status, raw, headers = self.ask("GET", path)
            self.assertEqual(status, 200, path)
            self.assertTrue(raw)
            self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertEqual(self.ask("GET", "/../../data/options.json")[0], 404)
        status, raw, _ = self.ask("GET", "/api/state")
        state = json.loads(raw)
        self.assertEqual(state["batteries"][0]["settings"]["settings_password"], True)
        self.assertEqual({(b["locked"], b["changeable"]) for b in state["batteries"]}, {(None, True)})
        self.assertFalse(any(f'"{secret}"' in raw.decode() for secret in SECRETS))
        self.assertEqual(json.loads(self.ask("POST", "/api/passwords", {"battery": first.id})[1])["settings_password"],
                         "123456")
        self.assertFalse(any(secret in json.dumps(self.events()) for secret in SECRETS))

    def test_change_and_refusals(self):
        first, _ = self.ready()
        change = {"battery": first.id, "key": "cell_ovp", "old": 3.6, "new": 3.62}
        self.assertEqual(self.ask("POST", "/api/change", change, {})[0], 403)  # a page of another site
        self.assertEqual(json.loads(self.ask("POST", "/api/change", change)[1]), {"outcome": "done"})
        self.assertEqual(json.loads(self.ask("POST", "/api/change", change)[1]), {"outcome": "moved"})
        self.assertEqual(json.loads(self.ask("POST", "/api/change", change | {"old": 3.62, "new": 3.0})[1]),
                         {"outcome": "invalid"})
        secret = {"battery": first.id, "key": "settings_password", "new": "654321"}
        self.assertEqual(json.loads(self.ask("POST", "/api/change", secret)[1]), {"outcome": "done"})
        self.assertNotIn("654321", json.dumps(self.events()))
        for path, body in (("/api/change", change | {"key": "none"}), ("/api/change", change | {"new": "3.6"}),
                           ("/api/change", []), ("/api/change", b"{"), ("/api/command", {"battery": first.id, "name": "update"}),
                           ("/api/command", {"battery": first.id, "name": "calibrate_voltage", "value": 900})):
            self.assertEqual(self.ask("POST", path, body)[0], 400, body)
        self.assertEqual(self.ask("POST", "/api/change", bytes(5000))[0], 413)
        self.assertEqual(json.loads(self.ask("POST", "/api/log", {"battery": first.id})[1])["outcome"], "done")

    def holds(self, seen, board, info: dict, settings: dict):
        """The board now has these values, and the app has read them."""
        board.changed[P.INFO] |= info
        board.changed[P.SETTINGS] |= settings
        self.hub.submit(seen.id, lambda b: C.Command(b.address, "set_clock"), "t").done.wait(5)
        until(lambda: (b := self.hub.find(seen.id).battery) and info.items() <= b.info.items()
              and settings.items() <= b.settings.items())

    def test_heating_temperatures(self):
        """Their order depends on the firmware, and an update across 15.41 costs every setting."""
        first, _ = self.ready()
        board, path = self.converters[0].board.packs[0], f"/api/firmware?battery={first.id}"
        original, web.F.load = web.F.load, lambda data: firmware(data.decode())
        try:
            for version, start, stop, wrong, lost in (("15.39", 60, 50, 40, {"15.38": False, "15.41": True}),
                                                      ("15.41", 0, 10, 20, {"15.42": False, "15.39": True})):
                self.holds(first, board, {"firmware": version}, {"heat_start": start, "heat_stop": stop})
                asked = {"battery": first.id, "key": "heat_start", "old": start, "new": wrong}
                self.assertEqual(json.loads(self.ask("POST", "/api/change", asked)[1]), {"outcome": "invalid"})
                state = json.loads(self.ask("GET", "/api/state")[1])
                battery = next(b for b in state["batteries"] if b["id"] == first.id)
                self.assertEqual(battery["heating"][0], "heat_stop" if start > stop else "heat_start")
                for new, expected in lost.items():
                    answer = json.loads(self.ask("POST", path, new.encode())[1])
                    self.assertEqual(answer["loses_settings"], expected, (version, new))
        finally:
            web.F.load = original

    def test_firmware(self):
        first, _ = self.ready()
        board = self.converters[0].board.packs[0]
        board.changed[P.INFO] |= {"model": "JK_TEST", "firmware": "15.10"}
        until(lambda: self.hub.submit(first.id, lambda b: C.Command(b.address, "set_clock"), "t").done.wait(5))
        until(lambda: self.hub.find(first.id).battery.info["model"] == "JK_TEST")
        path = f"/api/firmware?battery={first.id}"
        self.assertEqual(json.loads(self.ask("POST", path, b"not a firmware")[1]), {"valid": False})
        original, web.F.load = web.F.load, lambda data: firmware("15.20" if data == b"new" else "15.05")
        try:
            old = json.loads(self.ask("POST", path, b"old")[1])
            self.assertEqual(old["objections"], [["older", True]])
            asked = {"battery": first.id, "token": old["token"], "isolated": True}
            self.assertEqual(self.ask("POST", "/api/flash", asked)[0], 409)
            self.assertEqual(self.ask("POST", "/api/flash", asked | {"force": True})[0], 409)  # used once
            new = json.loads(self.ask("POST", path, b"new")[1])
            self.assertEqual(self.ask("POST", "/api/flash", {"battery": first.id, "token": new["token"]})[0], 409 - 9)
            new = json.loads(self.ask("POST", path, b"new")[1])
            self.assertEqual(self.ask("POST", "/api/flash", asked | {"token": new["token"]})[0], 200)
            flash = until(lambda: (f := json.loads(self.ask("GET", "/api/state")[1])["flash"])["outcome"] and f, 60)
            self.assertEqual((flash["outcome"], flash["version"], flash["sent"]), ("done", "15.20", flash["total"]))
        finally:
            web.F.load = original


def firmware(version: str):
    image = bytearray(range(256)) * 8
    struct.pack_into("<II", image, 0, 0x20001000, 0x08001000)
    for at, text in ((0x200, version), (0x210, "Jan  1 2026"), (0x250, "JK_TEST")):
        image[at : at + 16] = text.encode().ljust(16, b"\0")
    return web.F.Firmware(bytes(image), "JK_TEST", version, "Jan  1 2026", None)


class Strangers(Web):
    allowed = web.INGRESS

    def test_page(self):
        for path in ("/", "/health", "/api/state"):
            self.assertEqual(self.ask("GET", path)[0], 403)

    test_change_and_refusals = test_firmware = test_heating_temperatures = (
        lambda self: self.assertEqual(self.ask("POST", "/api/change", {})[0], 403))


class Visitors(unittest.TestCase):
    """What the page does of its connections. No battery is needed for that."""

    def setUp(self):
        logging.disable(logging.NOTSET)
        self.addCleanup(logging.disable, logging.CRITICAL)
        self.server = web.serve(types.SimpleNamespace(allowed=None), "127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def test_one_who_hangs_up(self):
        """As the watchdog of Home Assistant: it must neither fill the log nor stop the page."""
        with self.assertLogs("jk_bms", "DEBUG") as logs, contextlib.redirect_stderr(io.StringIO()) as errors:
            for _ in range(3):
                with socket.create_connection(self.server.server_address) as visitor:
                    visitor.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                    visitor.sendall(b"GET /health HTTP/1.1\r\nHost: app\r\n\r\n")
                    self.assertTrue(visitor.recv(1))
            until(lambda: sum("closed by 127.0.0.1" in line for line in logs.output) == 3)
        self.assertEqual(errors.getvalue(), "")
        self.assertFalse([r for r in logs.records if r.levelno > logging.DEBUG])

    def test_real_failure_is_reported(self):
        with self.assertLogs("jk_bms", "ERROR") as logs, contextlib.redirect_stderr(io.StringIO()):
            with socket.create_connection(self.server.server_address) as visitor:
                visitor.sendall(b"GET /api/state HTTP/1.1\r\nHost: app\r\n\r\n")  # this page has none
                self.assertEqual(visitor.recv(1), b"")
            until(lambda: logs.output)
        self.assertIn("AttributeError", logs.output[0])


class Kept(unittest.TestCase):
    def test_journal(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "jk_bms.db"
            journal = Journal(path, keep_entries=120)
            for n in range(130):
                journal.record("app" if n % 2 else "change", "app_started", n=n)
            journal.keep("batteries", {"a": 1})
            journal.close()
            journal = Journal(path)  # after a restart
            page = journal.page()
            self.assertEqual((page["entries"][0]["details"]["n"], len(page["entries"])), (129, 50))
            self.assertRegex(page["entries"][0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
            count = 50
            while page["next"]:
                page = journal.page(page["next"])
                count += len(page["entries"])
            self.assertEqual(count, 120)
            self.assertEqual({e["category"] for e in journal.page(category="change")["entries"]}, {"change"})
            self.assertEqual(journal.recall("batteries", None), {"a": 1})
            journal._db.execute("UPDATE activity SET epoch = epoch - 31 * 86400")
            journal.record("app", "app_started")
            self.assertEqual(len(journal.page()["entries"]), 1)
            journal.close()
            path.write_bytes(b"not a database at all, for sure" * 100)
            Journal(path).close()

    def test_a_journal_that_cannot_be_opened_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "jk_bms.db"
            path.mkdir()  # whoever runs the test, this cannot be opened
            journal = Journal(path)
            journal.record("app", "app_started")
            self.assertEqual(len(journal.page()["entries"]), 1)
            journal.close()
            self.assertTrue(path.exists())


class Texts(unittest.TestCase):
    def test_the_page_is_wholly_in_french(self):
        code, texts = ((STATIC / name).read_text(encoding="utf-8") for name in ("app.js", "texts.js"))
        french = set(FRENCH) | set(re.findall(r'"((?:[^"\\]|\\.)*)":\s', texts.split("PAGE_ENGLISH")[0]))
        used = set(re.findall(r'\bt\([^()"]*"((?:[^"\\]|\\.)+)"', code))
        used |= set(re.findall(r'\? "([A-Z][^"]+)" : "', code)) | set(re.findall(r'" : "([A-Z][^"]+)"\)', code))
        for block in re.findall(r"const (?:REASONS|OUTCOMES|OBJECTIONS) = \{(.*?)\n?\};", code, re.DOTALL):
            used |= {v for v in re.findall(r':\s+"([^"]+)"', block)}
        used |= set(re.findall(r'const LOSES_SETTINGS = "([^"]+)"', code))
        for heads in re.findall(r"table\(\[([^\]]*)\]", code):
            used |= set(re.findall(r'"([^"]+)"', heads))
        self.assertGreater(len(used), 120)
        self.assertEqual({u for u in used if u not in french} - {"done", "EN"}, set())  # those two are not shown

    def test_each_outcome_has_its_words(self):
        code = (STATIC / "app.js").read_text(encoding="utf-8")
        known = re.search(r"const OUTCOMES = \{(.*?)\n\};", code, re.DOTALL)[1]
        self.assertEqual({o.value for o in C.Outcome} - set(re.findall(r"(\w+): \"", known)), set())

    def test_the_entities_are_wholly_in_french(self):
        names = {e.name for mode in (True, False) for e in E.entities(full_battery(), mode, "fr")}
        names |= {name for _, name, _, _ in E.bank_entities()}
        self.assertEqual({n for n in names if n not in FRENCH}, set())

    def test_each_event_has_its_words(self):
        texts = (STATIC / "texts.js").read_text(encoding="utf-8")
        package = Path(web.__file__).parent
        code = "".join((package / f"{name}.py").read_text(encoding="utf-8") for name in ("hub", "mqtt", "web", "__main__"))
        events = set(re.findall(r'record\(\s*"\w+",\s*"(\w+)"', code)) | set(re.findall(r'return "(\w+_\w+)", \{', code))
        events |= {"alarm_raised", "alarm_cleared", "warning_raised", "warning_cleared", "battery_back", "battery_lost",
                   "read_only_on", "read_only_off"}
        self.assertEqual({e for e in events if texts.count(f'"{e}":') != 2}, set())


if __name__ == "__main__":
    unittest.main()
