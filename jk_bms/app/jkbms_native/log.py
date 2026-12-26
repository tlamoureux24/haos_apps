"""What a board remembers: the last fifty events, and detailed records.

Both come as native frames, whichever way they are asked for.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from . import protocol as P

EVENTS, RECORDS = 5, 6
SLOTS = 50
RECORD = struct.Struct("<I4B2HHh2H3bB")


@dataclass(frozen=True)
class Event:
    uptime: int  # what the total running time was
    code: int


@dataclass(frozen=True)
class Record:
    clock: int  # as the clock of the board was set
    code: int
    states: int  # charge, discharge, balancing, heating
    highest_cell: int  # counted from 0
    lowest_cell: int
    highest: float
    lowest: float
    voltage: float
    current: float
    remaining: float
    capacity: float
    hottest: int
    coldest: int
    mos: int
    heating: float


@dataclass
class Log:
    """The newest first."""

    records: list[Record] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)


def frames(raw: bytes, table: int) -> list[bytes]:
    """The payloads of this table among what was received."""
    found, at = [], raw.find(P.HEADER)
    while at >= 0:
        frame = raw[at : at + P.FRAME_LEN]
        good = P.frame_ok(frame)
        if good and frame[4] == table:
            found.append(frame[P.PAYLOAD_OFFSET : -1])
        at = raw.find(P.HEADER, at + (P.FRAME_LEN if good else 1))
    return found


def records(payloads: list[bytes]) -> list[Record]:
    out = {}
    for payload in payloads:
        first, count = struct.unpack_from("<HB", payload)
        for i in range(min(count, (len(payload) - 3) // RECORD.size)):
            clock, code, states, high, low, vh, vl, v, a, ah, full, hot, cold, mos, heat = (
                RECORD.unpack_from(payload, 3 + i * RECORD.size))
            out[first + i] = Record(clock, code, states, high, low, vh / 1000, vl / 1000, v / 100,
                                    a / 10, ah / 10, full / 10, hot, cold, mos, heat / 10)
    return [out[i] for i in sorted(out, reverse=True)]


def events(payloads: list[bytes]) -> list[Event]:
    if not payloads:
        return []
    total = struct.unpack_from("<I", payloads[0])[0]
    kept = min(total, SLOTS)
    at = [5 + 5 * ((total - 1 - i) % SLOTS) for i in range(kept)]
    return [Event(*struct.unpack_from("<IB", payloads[0], a)) for a in at]
