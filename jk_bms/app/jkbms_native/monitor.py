"""Decides whether to listen or to ask, and keeps the batteries up to date.

A JK board set to address 0 is a bus master on its UART2 port: it polls the
other boards itself, about every 15 seconds. Two masters on one RS485 pair
talk over each other, so in automatic mode this listens first and only asks
when the bus has stayed silent for longer than that.

Anything is only ever changed on a connection said to lead to one BMS, where
a single board answers and no master was heard. See :meth:`Monitor._locked`.
"""

from __future__ import annotations

import datetime
import enum
import queue
import socket
import threading
import time
from collections.abc import Callable
from typing import Protocol
from urllib.parse import urlsplit

from . import changes as C
from . import firmware as F
from . import log as L
from . import protocol as P
from .model import Battery, Locked

QUIET_BEFORE_ASKING = 20.0
REPLY_TIMEOUT = 0.35
# The board does not hear a request sent right behind its previous answer.
TURNAROUND, TURNAROUND_MAX = 0.03, 0.40
POLL_EVERY, SETTINGS_EVERY, RESCAN_EVERY = 2.0, 60.0, 30.0
ATTEMPTS = 3
REOPEN_AFTER = 3.0
REQUEST_KEPT = 10.0  # a change that could not be sent by then is dropped
READ_BACK_EVERY = 0.3
CONNECT_TIMEOUT = 3.0
LOG_SILENCE, LOG_LIMIT = 1.5, 30.0
LOADER_START, BLOCK_TIMEOUT, BLOCK_TRIES = 60.0, 10.0, 12
RESTART_TIMEOUT = 60.0  # after a new firmware
RECONNECT_TIMEOUT = 300.0  # while a firmware is half sent


class Mode(enum.Enum):
    AUTO = "auto"
    LISTEN = "listen"
    ASK = "ask"


class State(enum.Enum):
    WAITING = "waiting"  # listening before deciding
    LISTENING = "listening"
    UNKNOWN_TRAFFIC = "unknown_traffic"
    SCANNING = "scanning"
    ASKING = "asking"
    NOBODY = "nobody"
    LOST = "lost"  # the port failed; it is tried again


class Link(Protocol):
    def read_available(self) -> bytes: ...
    def write(self, data: bytes) -> object: ...
    def close(self) -> None: ...


class SerialLink:
    def __init__(self, port: str, baud: int = 115200):
        import serial

        # exclusive: refuse to share the port with another program.
        self._serial = serial.Serial(port, baud, timeout=0, exclusive=True)

    def read_available(self) -> bytes:
        return self._serial.read(4096)

    def write(self, data: bytes) -> None:
        self._serial.write(data)
        self._serial.flush()

    def close(self) -> None:
        self._serial.close()


def network_address(url: str) -> tuple[str, int]:
    """Host and port of ``tcp://host:port``; ValueError if it is not one."""
    parts = urlsplit(url)
    if parts.scheme != "tcp" or not parts.hostname or not parts.port or parts.path:
        raise ValueError(url)
    return parts.hostname, parts.port


class NetworkLink:
    """An RS485 to Ethernet converter that passes the bytes through unchanged."""

    # Added to the reply timeouts: the converter gathers bytes into packets.
    latency = 0.25

    def __init__(self, url: str):
        try:
            self._socket = socket.create_connection(network_address(url), CONNECT_TIMEOUT)
        except ValueError as exc:  # an address that cannot be one
            raise OSError(str(exc)) from exc
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # While listening nothing is ever sent, so a converter that loses its
        # power would go unnoticed. These probes carry no data: the converter
        # answers them itself and puts nothing on the bus.
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 10)
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 5)
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        self._socket.setblocking(False)

    def read_available(self) -> bytes:
        try:
            data = self._socket.recv(4096)
        except BlockingIOError:
            return b""
        if not data:
            raise ConnectionError("connection closed by the converter")
        return data

    def write(self, data: bytes) -> None:
        self._socket.sendall(data)

    def close(self) -> None:
        self._socket.close()


Request = C.Change | C.Command | C.ReadLog | F.Flash


class Monitor:
    """Runs until :meth:`stop`; call :meth:`run` from its own thread."""

    def __init__(
        self,
        open_link: Callable[[], Link],
        mode: Mode,
        on_battery: Callable[[Battery], None],
        on_state: Callable[[State, str], None],
        quiet_before_asking: float = QUIET_BEFORE_ASKING,
        poll_every: float = POLL_EVERY,
        reply_timeout: float = REPLY_TIMEOUT,
        on_change: Callable[[Request, C.Outcome], None] = lambda request, outcome: None,
        on_log: Callable[[int, L.Log], None] = lambda address, log: None,
        on_progress: Callable[[int, int], None] = lambda sent, total: None,
    ):
        self._open = open_link
        self._mode = mode
        self._on_battery = on_battery
        self._on_state = on_state
        self._quiet = quiet_before_asking
        self.poll_every = poll_every  # may be changed at any time
        self._reply_timeout = reply_timeout
        self._on_change = on_change
        self._on_log = on_log
        self._on_progress = on_progress
        self._wanted: queue.Queue[tuple[float, Request]] = queue.Queue()
        self._opened = 0.0
        self._present: list[int] = []
        self._stop = threading.Event()
        self._state: tuple[State, str] | None = None
        self._turnaround = TURNAROUND
        self._ready_at = 0.0
        self._answered: set[int] = set()
        self._listener = P.Listener()
        self.batteries: dict[int, Battery] = {}

    def stop(self) -> None:
        self._stop.set()

    def request(self, wanted: Request) -> None:
        """Ask for a change, from any thread; ``on_change`` says what became of it."""
        if self._mode is Mode.ASK:
            self._wanted.put((time.monotonic(), wanted))
        else:
            self._on_change(wanted, C.Outcome.NOT_SENT)

    def run(self) -> None:
        while not self._stop.is_set():
            link = None
            try:
                link = self._open()
                self._listener = P.Listener()
                self._opened = time.monotonic()
                self._session(link)
            except OSError as exc:  # pyserial's SerialException is one
                self._say(State.LOST, str(exc))
                self._stop.wait(REOPEN_AFTER)
            finally:
                if link is not None:
                    link.close()
                self._present = []
                self._drop_requests()  # none may surface later, on a new connection

    def _session(self, link: Link) -> None:
        asking = self._mode is Mode.ASK
        while not self._stop.is_set():
            if not asking:
                self._listen(link)
            if not self._stop.is_set():
                self._ask(link)
            asking = False  # _ask only returns early when a master shows up

    def _say(self, state: State, detail: str = "") -> None:
        if self._state != (state, detail):
            self._state = (state, detail)
            self._on_state(state, detail)

    # -- listening: nothing in here writes to the link ----------------------

    def _listen(self, link: Link) -> None:
        """Return only when asking is safe, or when stopped."""
        quiet_since = time.monotonic()
        undecided = self._mode is Mode.AUTO and not self._listener.master_seen
        self._say(State.WAITING if undecided else State.LISTENING)
        while not self._stop.wait(0.02):
            data = link.read_available()
            if data:
                quiet_since = time.monotonic()
                self._heard(data)
                if self._listener.master_seen:
                    self._say(State.LISTENING)
                elif self._listener.bytes_heard > 2 * (P.FRAME_LEN + P.ACK_LEN):
                    self._say(State.UNKNOWN_TRAFFIC)
            elif (
                self._mode is Mode.AUTO
                and not self._listener.master_seen
                and time.monotonic() - quiet_since > self._quiet
            ):
                return

    def _heard(self, data: bytes) -> None:
        for item in self._listener.feed(data):
            self._store(item.address, item.table, item.values, asked=False)

    def _store(self, address: int, table: int, values: dict, asked: bool) -> None:
        battery = self.batteries.setdefault(address, Battery(address))
        battery.asked = asked
        battery.locked = self._locked(address) if asked else Locked.BUS
        battery.unlocks_at = self._opened + self._quiet
        battery.every = self.poll_every
        battery.update(table, values)
        if battery.updated:
            self._on_battery(battery)

    # -- asking ---------------------------------------------------------------

    def _ask(self, link: Link) -> None:
        """Poll until stopped, or until another master is heard in AUTO."""
        self._present = []
        details_due = 0.0
        scan_due = 0.0
        while not self._stop.is_set():
            started, every = time.monotonic(), self.poll_every
            if not self._present and started >= scan_due:
                self._say(State.SCANNING)
                self._present = self._scan(link)
                scan_due = time.monotonic() + RESCAN_EVERY
                details_due = 0.0
                self._say(State.ASKING if self._present else State.NOBODY)
            if self._apply_requests(link):
                details_due = 0.0  # show the settings as the board has them now
            with_details = bool(self._present) and time.monotonic() >= details_due
            answered = False
            for address in self._present:
                if self._stop.is_set():
                    return
                tables = [P.RUNTIME] + ([P.INFO, P.SETTINGS] if with_details else [])
                for table in tables:
                    try:
                        self._store(address, table, self._read_table(link, address, table), asked=True)
                        answered = True
                    except P.ProtocolError:
                        break  # its card ages and says so; try again next time
            if with_details:
                details_due = time.monotonic() + SETTINGS_EVERY
            if self._present and not answered:
                self._present = []
            if self._must_step_back():
                return
            unlocks_at = self._opened + self._quiet
            while (time.monotonic() - started < every and every == self.poll_every
                   and not started < unlocks_at <= time.monotonic()  # to say at once that it is
                   and self._wanted.empty() and not self._stop.wait(0.02)):
                pass

    def _must_step_back(self) -> bool:
        return self._mode is Mode.AUTO and self._listener.master_seen

    def _scan(self, link: Link) -> list[int]:
        found: dict[int, bytes] = {}
        for address in range(16):
            if self._stop.is_set():
                break
            try:
                found[address] = self._read_span(link, address, P.INFO, *P.SERIAL_SPAN, attempts=1)
            except P.ProtocolError:
                pass
        # Should a board alone on its port also answer to 0, Modbus's address
        # for everyone, it must not be shown twice.
        serial = found.get(0, b"").strip(b"\0")
        if serial and any(a and s.strip(b"\0") == serial for a, s in found.items()):
            del found[0]
        return list(found)

    def _read_table(self, link: Link, address: int, table: int) -> dict:
        values: dict = {}
        for start, end, required in P.SPANS[table]:
            try:
                raw = self._read_span(link, address, table, start, end)
            except P.ProtocolError:
                if required:
                    raise
                continue
            values.update(P.decode(table, raw, ">", start))
        return {name: value for name, value in values.items() if name not in P.NOT_IN_REPLIES}

    def _read_span(
        self, link: Link, address: int, table: int, start: int, end: int, attempts: int = ATTEMPTS
    ) -> bytes:
        request = P.read_request(address, table, start, end)
        for attempt in range(attempts):
            reply = self._exchange(link, request, P.read_reply_length(start, end))
            try:
                raw = P.parse_read_reply(address, end - start, reply)
                self._answered.add(address)
                return raw
            except P.ProtocolError as exc:
                if reply and not exc.refused:
                    self._heard(reply)  # perhaps a master talking over us
                if not reply and address in self._answered:
                    self._turnaround = min(2 * self._turnaround, TURNAROUND_MAX)
                if exc.refused or attempt == attempts - 1 or self._stop.is_set():
                    raise
        raise AssertionError("unreachable")

    def _clear(self, link: Link) -> None:
        """Let the board get ready to hear us, and hear who else is talking."""
        self._stop.wait(max(0.0, self._ready_at - time.monotonic()))
        stray = link.read_available()
        if stray:  # not an answer to us
            self._heard(stray)

    def _exchange(self, link: Link, request: bytes, expected: int) -> bytes:
        self._clear(link)
        if self._must_step_back():
            raise P.ProtocolError("another master is using the bus")
        latency = getattr(link, "latency", 0.0)
        link.write(request)
        reply = bytearray()
        deadline = time.monotonic() + self._reply_timeout + latency
        while len(reply) < expected and time.monotonic() < deadline:
            data = link.read_available()
            if data:
                reply += data
                deadline = time.monotonic() + 0.05 + latency
                if len(reply) >= 5 and reply[1] & 0x80:
                    break
            else:
                time.sleep(0.003)
        self._ready_at = time.monotonic() + self._turnaround
        return bytes(reply)

    # -- changing a setting ----------------------------------------------------

    def _locked(self, address: int) -> Locked | None:
        """Never on a bus: only a board alone on a connection said to be its own,
        open for longer than a master can stay silent."""
        if self._mode is not Mode.ASK:
            return Locked.BUS
        if self._listener.master_seen:
            return Locked.MASTER
        if self._present != [address]:
            return Locked.SEVERAL
        return Locked.SOON if time.monotonic() - self._opened < self._quiet else None

    def _may_change(self, address: int) -> bool:
        return self._locked(address) is None

    def _drop_requests(self) -> None:
        while not self._wanted.empty():
            self._on_change(self._wanted.get()[1], C.Outcome.NOT_SENT)

    def _apply_requests(self, link: Link) -> bool:
        applied = False
        while not self._wanted.empty() and not self._stop.is_set():
            asked_at, wanted = self._wanted.get()
            outcome = C.Outcome.NOT_SENT
            sent: list[bytes] = []
            apply = {C.Change: self._apply, C.Command: self._command,
                     C.ReadLog: self._read_log, F.Flash: self._flash}[type(wanted)]
            try:
                if time.monotonic() - asked_at < REQUEST_KEPT and self._may_change(wanted.address):
                    outcome = apply(link, wanted, sent)
            except P.ProtocolError:
                outcome = C.Outcome.UNKNOWN if sent else C.Outcome.NOT_SENT
            except _Reopen as exc:
                self._on_change(wanted, exc.outcome)
                raise
            except OSError:
                self._on_change(wanted, C.Outcome.UNKNOWN if sent else C.Outcome.NOT_SENT)
                raise
            self._on_change(wanted, outcome)
            applied = True
        return applied

    def _send(self, link: Link, address: int, request: bytes, sent: list[bytes]) -> bytes | None:
        """Send this once, unless a master has spoken meanwhile."""
        self._clear(link)
        if not self._may_change(address):
            return None
        sent.append(request)
        return self._exchange(link, request, P.WRITE_REPLY_LEN)

    def _apply(self, link: Link, change: C.Change, sent: list[bytes]) -> C.Outcome:
        """Look, write once, look again. What is read back decides; the answer only where nothing can be."""
        address, key = change.address, change.key
        if key not in C.EDITABLE:
            return C.Outcome.NOT_SENT
        table, start, end = C.span(key)
        values = self._read_table(link, address, P.SETTINGS)
        before = self._read_span(link, address, table, start, end)
        readable = key not in P.NOT_IN_REPLIES
        if readable and C.read(key, before) != change.old:
            return C.Outcome.MOVED
        known = self.batteries.get(address)
        if C.problem(values | {"firmware": known and known.info.get("firmware")}, key, change.new):
            return C.Outcome.INVALID
        after = C.patched(key, before, change.new)
        request = C.request(address, key, after)
        reply = self._send(link, address, request, sent)
        if reply is None:
            return C.Outcome.NOT_SENT
        unchanged = C.Outcome.UNCHANGED
        try:
            P.check_write_reply(request, reply)
            if not readable:
                return C.Outcome.ACCEPTED
        except P.ProtocolError as exc:
            if exc.refused:
                unchanged = _refusal(exc)
            if not readable:
                return unchanged if exc.refused else C.Outcome.UNKNOWN
        for attempt in range(ATTEMPTS):
            if attempt:
                self._stop.wait(READ_BACK_EVERY)
            now = self._read_span(link, address, table, start, end)
            if now == after:
                return C.Outcome.DONE
        return unchanged if now == before else C.Outcome.DIFFERENT

    def _command(self, link: Link, command: C.Command, sent: list[bytes]) -> C.Outcome:
        """A command leaves nothing to read back: the board's answer is all there is."""
        value = command.value
        if command.name == "set_clock":  # now, not when it was asked for
            value = round((datetime.datetime.now() - datetime.datetime(2020, 1, 1)).total_seconds())
        request = P.command_request(command.address, command.name, value)
        reply = self._send(link, command.address, request, sent)
        if reply is None:
            return C.Outcome.NOT_SENT
        try:
            P.check_write_reply(request, reply)
        except P.ProtocolError as exc:
            if exc.refused:
                return _refusal(exc)
            return C.Outcome.SENT if command.name in C.SILENT else C.Outcome.UNKNOWN
        return C.Outcome.DONE

    def _read_log(self, link: Link, wanted: C.ReadLog, sent: list[bytes]) -> C.Outcome:
        """Has the board send what it remembers, which changes nothing in it."""
        found, answered = {}, False
        for name, table in (("read_records", L.RECORDS), ("read_events", L.EVENTS)):
            request = P.command_request(wanted.address, name)
            self._clear(link)
            if not self._may_change(wanted.address):
                return C.Outcome.NOT_SENT
            sent.append(request)
            link.write(request)
            raw = bytearray()
            started = heard = time.monotonic()
            refusal = None
            while time.monotonic() - heard < LOG_SILENCE and time.monotonic() - started < LOG_LIMIT:
                if data := link.read_available():
                    raw += data
                    heard = time.monotonic()
                    try:
                        P.check_write_reply(request, bytes(raw[-P.WRITE_REPLY_LEN:]))
                        answered = True
                        break
                    except P.ProtocolError:
                        pass
                    try:
                        P.check_write_reply(request, bytes(raw[-5:]))
                    except P.ProtocolError as exc:
                        if exc.refused:
                            refusal = exc
                            break
                else:
                    time.sleep(0.003)
            self._ready_at = time.monotonic() + self._turnaround
            if refusal:
                return _refusal(refusal)
            found[table] = L.frames(bytes(raw), table)
        if not answered and not any(found.values()):
            return C.Outcome.UNKNOWN
        self._on_log(wanted.address, L.Log(L.records(found[L.RECORDS]), L.events(found[L.EVENTS])))
        return C.Outcome.DONE

    # -- a new firmware ---------------------------------------------------------

    def _flash(self, link: Link, wanted: F.Flash, sent: list[bytes]) -> C.Outcome:
        """Once started, nothing but its end stops this: not even :meth:`stop`."""
        address, new = wanted.address, wanted.firmware
        info = self._read_table(link, address, P.INFO)
        old = info.get("firmware", "")
        if not F.allowed(new, info.get("model", ""), old, wanted.force):
            return C.Outcome.INVALID
        self._clear(link)
        if not self._may_change(address):
            return C.Outcome.NOT_SENT
        self._on_progress(0, new.blocks)
        sent.append(P.command_request(address, "update", 0))
        link.write(sent[0])  # it restarts instead of answering
        lines = [link]  # the last one is in use
        started = complete = False
        version = None
        try:
            started, complete = self._transfer(lines, new)
            version = self._version_after(lines[-1], address, RESTART_TIMEOUT if started else 5.0)
        except OSError:
            started = True  # or nobody knows
        finally:
            for line in lines[1:]:
                line.close()
        if version is None:
            outcome = C.Outcome.BROKEN if started and not complete else C.Outcome.UNKNOWN
        elif version == new.version and complete:
            outcome = C.Outcome.DONE
        elif not started or version == old != new.version:
            outcome = C.Outcome.UNCHANGED
        elif version == new.version:
            outcome = C.Outcome.INCOMPLETE
        else:
            outcome = C.Outcome.DIFFERENT if complete else C.Outcome.BROKEN
        if len(lines) > 1:  # the session needs a connection of its own again
            raise _Reopen(outcome)
        return outcome

    def _transfer(self, lines: list[Link], new: F.Firmware) -> tuple[bool, bool]:
        """Whether the loader started, and whether it took every block.

        After the last one it may leave without being heard. That is a success,
        unless it had refused this block: the end marks behind it could have
        made it leave without the block.
        """
        current, sending, tries, total = 0, 0, 0, new.blocks
        refused = False  # the last block, at least once
        while True:
            try:
                answer = self._control(lines[-1], BLOCK_TIMEOUT if current else LOADER_START)
                if answer == F.CAN or (answer is None and not current) or tries >= BLOCK_TRIES:
                    return current > 0, current == total and not refused and answer != F.CAN
                if answer == F.ACK:
                    if sending == total:
                        self._on_progress(total, total)
                        return True, True
                    current, tries = sending + 1, 0
                elif not current:
                    current = 1
                else:
                    tries += 1
                    refused |= answer == F.NAK and sending == total
                # Refused again and again: perhaps it has this block, and its
                # acknowledgement got lost. It checks the numbers itself.
                sending = min(current + (tries % 4 == 3), total)
                lines[-1].write(F.block(new.image, sending))
                self._on_progress(current - 1, total)
            except OSError:
                lines.append(self._reopen())

    def _control(self, link: Link, timeout: float) -> int | None:
        """The loader's answer. A refusal may be an old one: what follows it counts."""
        until, answer = time.monotonic() + timeout, None
        while time.monotonic() < until:
            for byte in link.read_available():
                if byte in (F.ACK, F.NAK, F.CAN):
                    answer = byte
            if answer in (F.ACK, F.CAN):
                return answer
            if answer == F.NAK:
                until = min(until, time.monotonic() + 0.05 + getattr(link, "latency", 0.0))
            time.sleep(0.002)
        return answer

    def _reopen(self) -> Link:
        until = time.monotonic() + RECONNECT_TIMEOUT
        while True:
            try:
                return self._open()
            except OSError:
                if time.monotonic() > until:
                    raise
                time.sleep(1.0)

    def _version_after(self, link: Link, address: int, timeout: float) -> str | None:
        until = time.monotonic() + timeout
        field = P.TABLES[P.INFO]["firmware"]
        while time.monotonic() < until:
            request = P.read_request(address, P.INFO, field.offset, field.offset + field.size)
            time.sleep(0.5)
            link.read_available()
            link.write(request)
            reply, end = b"", time.monotonic() + self._reply_timeout + getattr(link, "latency", 0.0)
            while len(reply) < 5 + field.size and time.monotonic() < end:
                reply += link.read_available()
                time.sleep(0.003)
            try:
                return P.decode_field(field, P.parse_read_reply(address, field.size, reply), ">")
            except P.ProtocolError:
                pass
        return None


class _Reopen(ConnectionError):
    def __init__(self, outcome: C.Outcome):
        super().__init__("connection lost while sending the firmware")
        self.outcome = outcome


def _refusal(exc: P.ProtocolError) -> C.Outcome:
    return C.Outcome.UNSUPPORTED if exc.code == P.UNSUPPORTED else C.Outcome.REFUSED
