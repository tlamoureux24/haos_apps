"""The batteries seen through every channel, and the only way to change them."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from jkbms_native import changes as C
from jkbms_native.firmware import Flash
from jkbms_native.log import Log
from jkbms_native.model import Battery, distinct
from jkbms_native.monitor import POLL_EVERY, Mode, Monitor, Request, State

from .journal import Journal
from .links import open_link
from .settings import Channel, Settings

LOGGER = logging.getLogger("jk_bms")
# A battery overheard on the bus is given this long to answer on its own channel.
CLAIM_DELAY = 45.0
# Kept across restarts for a battery that only the bus can reach by then: all but what changes by itself,
# and the passwords.
NOT_KEPT = (*C.SECRET, "total_runtime")
WORKING = (State.ASKING, State.LISTENING)
SERIOUS = (C.Outcome.BROKEN, C.Outcome.INCOMPLETE, C.Outcome.UNKNOWN)


class Refused(Exception):
    """Nothing was sent, for a reason that ``args[0]`` names."""


@dataclass(frozen=True)
class Seen:
    """A battery as Home Assistant knows it."""

    id: str
    name: str
    battery: Battery
    channel: Channel


@dataclass(eq=False)
class Operation:
    request: Request
    battery: str
    who: str
    outcome: C.Outcome | None = None
    log: Log | None = None
    sent: int = 0
    total: int = 0
    done: threading.Event = field(default_factory=threading.Event)


def snapshot(battery: Battery, source: int) -> Battery:
    """A copy that the thread reading the board will not change under us."""
    return replace(battery, runtime=dict(battery.runtime), settings=dict(battery.settings), info=dict(battery.info),
                   source=source)


def identifier(battery: Battery) -> str | None:
    serial = re.sub(r"[^a-z0-9]+", "", (battery.info.get("serial") or "").lower())
    return f"jkbms_{serial}" if serial else None


class Hub:
    def __init__(self, settings: Settings, journal: Journal, opener: Callable = open_link, **monitor_options):
        self.settings, self.journal = settings, journal
        self._lock = threading.Lock()
        self._raw: dict[tuple[int, int], Battery] = {}
        self._known: dict[str, dict] = journal.recall("batteries", {})
        self._operations: list[tuple[int, Operation]] = []
        self._reported: dict[str, tuple[bool, frozenset]] = {}
        self._started = time.monotonic()
        self.claim_delay = CLAIM_DELAY
        self.finished = 0  # how many operations have ended, for whoever shows the settings
        self.states: list[tuple[State, str]] = [(State.WAITING, "")] * len(settings.channels)
        self._down: set[int] = set()
        self._threads: list[threading.Thread] = []
        # Never slower than usual, for the alarms.
        monitor_options = {"poll_every": min(POLL_EVERY, settings.update_interval)} | monitor_options
        self._monitors = [
            Monitor(
                lambda channel=channel: opener(channel, settings.read_only),
                Mode.LISTEN if channel.bus else Mode.ASK,
                on_battery=lambda battery, n=n: self._on_battery(n, battery),
                on_state=lambda state, detail, n=n: self._on_state(n, state, detail),
                on_change=lambda request, outcome, n=n: self._on_change(n, request, outcome),
                on_log=lambda address, log, n=n: self._on_log(n, log),
                on_progress=lambda sent, total, n=n: self._on_progress(n, sent, total),
                **monitor_options,
            )
            for n, channel in enumerate(settings.channels)
        ]

    def start(self) -> None:
        for n, monitor in enumerate(self._monitors):
            thread = threading.Thread(target=monitor.run, name=f"channel-{n + 1}", daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self, timeout: float = 5.0) -> None:
        """A firmware being sent is never cut short: only Home Assistant's own delay can."""
        for monitor in self._monitors:
            monitor.stop()
        for n, thread in enumerate(self._threads):
            while self._flashing(n) and thread.is_alive():
                thread.join(1.0)
            thread.join(timeout)

    # -- what the channels say, each from its own thread ------------------------

    def _on_battery(self, n: int, battery: Battery) -> None:
        copy = snapshot(battery, n)
        with self._lock:
            self._raw[n, battery.address] = copy
            found = identifier(copy) if copy.asked else None
            if found:
                channel = self.settings.channels[n]
                entry = {"address": copy.address, "channel": channel.url, "name": self._name(n, copy.address),
                         "info": {k: v for k, v in copy.info.items() if k not in NOT_KEPT}}
                # another board now sits where this one was
                stale = [i for i, e in self._known.items()
                         if i != found and (e["channel"], e["address"]) == (channel.url, copy.address)]
                if self._known.get(found) != entry or stale:
                    self._known = {i: e for i, e in self._known.items() if i not in stale} | {found: entry}
                    self.journal.keep("batteries", self._known)

    def _on_state(self, n: int, state: State, detail: str) -> None:
        self.states[n] = (state, detail)
        where = self.settings.channels[n].url.removeprefix("tcp://")
        if state is State.LOST and n not in self._down:
            self._down.add(n)
            self.journal.record("app", "channel_lost", "warning", channel=where, reason=detail)
        elif state in WORKING and n in self._down:
            self._down.discard(n)
            self.journal.record("app", "channel_back", channel=where)
        elif state in WORKING:
            LOGGER.info("Channel %s: %s", where, state.value)
        elif state in (State.NOBODY, State.UNKNOWN_TRAFFIC):
            LOGGER.warning("Channel %s: %s", where, state.value)

    def _current(self, n: int, request: Request | None = None) -> Operation | None:
        with self._lock:
            return next((op for m, op in self._operations if m == n and (request is None or op.request is request)),
                        None)

    def _flashing(self, n: int) -> bool:
        operation = self._current(n)
        return operation is not None and isinstance(operation.request, Flash)

    def _on_log(self, n: int, log: Log) -> None:
        if operation := self._current(n):
            operation.log = log

    def _on_progress(self, n: int, sent: int, total: int) -> None:
        if operation := self._current(n):
            operation.sent, operation.total = sent, total

    def _on_change(self, n: int, request: Request, outcome: C.Outcome) -> None:
        operation = self._current(n, request)
        if operation is None:
            return
        operation.outcome = outcome
        good = outcome in (C.Outcome.DONE, C.Outcome.ACCEPTED, C.Outcome.SENT)
        level = "info" if good else "error" if outcome in SERIOUS else "warning"
        event, details = describe(request)
        self.journal.record("change", event, level, operation.battery, outcome=outcome.value, by=operation.who,
                            **details)
        with self._lock:
            self._operations = [(m, op) for m, op in self._operations if op is not operation]
            self.finished += 1
        operation.done.set()

    # -- what the app knows -------------------------------------------------------

    def _name(self, n: int, address: int) -> str:
        given = self.settings.channels[n].name
        alone = sum(1 for m, _ in list(self._raw) if m == n) <= 1
        if given and not self.settings.channels[n].bus:
            return given if alone else f"{given} {address}"
        return f"JK BMS {address}"

    def batteries(self) -> list[Seen]:
        """Each battery once, whichever channels it is seen through."""
        with self._lock:
            raw, known = dict(self._raw), dict(self._known)
        direct = {c.url for c in self.settings.channels if not c.bus}
        seen: dict[str, Seen] = {}
        for battery in distinct([replace(b) for b in raw.values()]):
            channel = self.settings.channels[battery.source]
            if battery.asked:
                if not battery.info:
                    continue  # it has not said yet who it is
                found = identifier(battery) or f"jkbms_{battery.source + 1}_{battery.address}"
                name = self._name(battery.source, battery.address)
            else:
                owners = [i for i, e in known.items() if e["address"] == battery.address and e["channel"] in direct]
                if len(owners) == 1:
                    found, name = owners[0], known[owners[0]]["name"]
                    own = next((b for b in raw.values() if b.asked and identifier(b) == found), None)
                    battery = replace(battery, info=dict(own.info if own else known[found].get("info", {})))
                elif time.monotonic() - self._started < self.claim_delay and direct:
                    continue
                else:
                    found, name = f"jkbms_bus_{battery.address}", f"JK BMS {battery.address}"
            seen.setdefault(found, Seen(found, name, battery, channel))
        return list(seen.values())

    def find(self, battery_id: str) -> Seen | None:
        return next((s for s in self.batteries() if s.id == battery_id), None)

    def watch(self) -> None:
        """Note in the journal what has changed; to be called every second or so."""
        for seen in self.batteries():
            b = seen.battery
            alarms = frozenset([("alarm", n) for n in b.alarm_bits] + [("warning", n) for n in b.warning_bits])
            before = self._reported.get(seen.id)
            if before is None:
                self.journal.record("battery", "battery_found", battery=seen.name, address=b.address)
                before = (True, frozenset())
            if b.fresh != before[0]:
                self.journal.record("battery", "battery_back" if b.fresh else "battery_lost",
                                    "info" if b.fresh else "warning", seen.name)
            for kind, bit in sorted(alarms - before[1]):
                self.journal.record("battery", f"{kind}_raised", "error" if kind == "alarm" else "warning",
                                    seen.name, bit=bit)
            for kind, bit in sorted(before[1] - alarms):
                self.journal.record("battery", f"{kind}_cleared", battery=seen.name, bit=bit)
            self._reported[seen.id] = b.fresh, alarms

    # -- changing something -------------------------------------------------------

    def submit(self, battery_id: str, make: Callable[[Battery], Request], who: str) -> Operation:
        """Hand a request to the channel of this battery, or raise :class:`Refused`."""
        seen = self.find(battery_id)
        if seen is None:
            raise Refused("unknown_battery")
        request = make(seen.battery)
        if self.settings.read_only and not isinstance(request, C.ReadLog):
            event, details = describe(request)
            self.journal.record("security", "refused_read_only", "warning", seen.name, what=event, by=who, **details)
            raise Refused("read_only")
        if seen.channel.bus:
            raise Refused("bus")
        if not seen.battery.changeable or not seen.battery.fresh:
            raise Refused("not_ready")
        n = seen.battery.source
        if self._flashing(n):
            raise Refused("busy")
        operation = Operation(request, seen.name, who)
        with self._lock:
            self._operations.append((n, operation))
        self._monitors[n].request(request)
        return operation


def describe(request: Request) -> tuple[str, dict]:
    """What the journal may say of a request: never the value of a password."""
    if isinstance(request, C.Change):
        if request.key in C.SECRET:
            return "setting_changed", {"key": request.key}
        return "setting_changed", {"key": request.key, "old": request.old, "new": request.new}
    if isinstance(request, C.Command):
        value = {"value": request.value / 1000} if request.name.startswith("calibrate") else {}
        return "command_sent", {"command": request.name, **value}
    if isinstance(request, C.ReadLog):
        return "log_read", {}
    return "firmware_sent", {"version": request.firmware.version}
