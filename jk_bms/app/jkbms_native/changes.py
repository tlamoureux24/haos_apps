"""What can be changed on a board, within what limits, and what became of it.

The settings and limits are those of JK's own application; the order in which
the settings must stay is the one a board checks itself. A board may still
refuse some of them: the PB series takes its address from its switches.
"""

from __future__ import annotations

import enum
import itertools
from dataclasses import dataclass

from . import protocol as P
from .firmware import parse_version


@dataclass(frozen=True)
class Limits:
    low: float
    high: float
    decimals: int


@dataclass(frozen=True)
class Text:
    digits: bool = False
    shortest: int = 0
    longest: int = P.TEXT_WRITTEN


@dataclass(frozen=True)
class Choice:
    """One of a numbered list; ``offered`` is the field saying which exist."""

    names: str
    offered: str | None = None


CELL = Limits(1.2, 4.4, 3)
DELAY = Limits(2, 600, 0)
HOT = Limits(30, 80, 1)
COLD = Limits(-45, 20, 1)
MOS = Limits(50, 110, 1)
HEATING = Limits(-40, 100, 0)
SWITCH = Limits(0, 1, 0)
RAW = Limits(-2_000_000_000, 2_000_000_000, 0)
TRIGGER = Choice("trigger")

EDITABLE: dict[str, Limits | Text | Choice] = {
    "cell_count": Limits(2, 32, 0),
    "nominal_capacity": Limits(2, 20_000, 0),
    "charge_enabled": SWITCH,
    "discharge_enabled": SWITCH,
    "balance_enabled": SWITCH,
    "soc_100_v": CELL,
    "soc_0_v": CELL,
    "cell_rcv": CELL,
    "cell_rfv": CELL,
    "rcv_time": Limits(0.1, 25, 1),
    "rfv_time": Limits(0.1, 25, 1),
    "cell_ovp": CELL,
    "cell_ovpr": CELL,
    "cell_uvp": CELL,
    "cell_uvpr": CELL,
    "power_off_v": CELL,
    "smart_sleep_v": CELL,
    "smart_sleep_hours": Limits(1, 100, 0),
    "balance_start": Limits(1.2, 4.25, 3),
    "balance_trigger": Limits(0.003, 1, 3),
    "balance_max": Limits(0.3, 15, 1),
    "charge_ocp": Limits(1, 600, 1),
    "charge_ocp_delay": DELAY,
    "charge_ocp_release": DELAY,
    "discharge_ocp": Limits(1, 1200, 1),
    "discharge_ocp_delay": DELAY,
    "discharge_ocp_release": DELAY,
    "short_circuit_delay": Limits(0, 1_000_000, 0),
    "short_circuit_release": DELAY,
    "current_range": Limits(100, 20_000, 0),
    "charge_otp": HOT,
    "charge_otpr": HOT,
    "discharge_otp": HOT,
    "discharge_otpr": HOT,
    "charge_utp": COLD,
    "charge_utpr": COLD,
    "mos_otp": MOS,
    "mos_otpr": MOS,
    "heat_start": HEATING,
    "heat_stop": HEATING,
    "precharge_time": Limits(0, 300, 0),
    "emergency_minutes": Limits(1, 30, 0),
    "device_address": Limits(0, 15, 0),
    **{f"switch_{bit}": SWITCH for bit in range(16)},
    "record_every": Limits(5, 65_535, 0),  # the board keeps no more than 16 bits
    "buzzer_trigger": TRIGGER,
    "buzzer_from": RAW,
    "buzzer_until": RAW,
    "dry1_trigger": TRIGGER,
    "dry1_from": RAW,
    "dry1_until": RAW,
    "dry2_trigger": TRIGGER,
    "dry2_from": RAW,
    "dry2_until": RAW,
    "bluetooth_name": Text(shortest=1),
    "bluetooth_password": Text(shortest=1),
    "settings_password": Text(shortest=1),
    "user_data": Text(),
    "user_data_2": Text(),
    "made_on": Text(digits=True, shortest=6, longest=6),
    "agency": Limits(0, 65_535, 0),
    "uart1_protocol": Choice("uart", "uart1_offered"),
    "uart2_protocol": Choice("uart", "uart2_offered"),
    "can_protocol": Choice("can", "can_offered"),
    **{f"wire_offset_{n}": Limits(0, 2000, 3) for n in range(1, P.MAX_CELLS + 1)},
}
SECRET = ("bluetooth_password", "settings_password")

# Each one stays below the next.
CHAINS = (
    ("power_off_v", "cell_uvp", "soc_0_v", "cell_uvpr", "cell_ovpr", "soc_100_v", "cell_rcv", "cell_ovp"),
    ("charge_utp", "charge_utpr", "charge_otpr", "charge_otp"),
    ("discharge_otpr", "discharge_otp"),
    ("mos_otpr", "mos_otp"),
)


def heating_order(version: str | None) -> tuple[str, str] | None:
    """Which of the two heating temperatures stays below the other, if that is known.

    Until 15.39 they raise and end an alarm of the battery being too warm. Since
    15.41 they switch a heater on and off, so the order is the opposite one.
    """
    series, number = parse_version(version or "") or (0, 0)
    if series != 15:
        return None
    return ("heat_start", "heat_stop") if number > 39 else ("heat_stop", "heat_start")


def loses_settings(values: dict, version: str) -> bool:
    """Whether a board with these settings replaces them all when it starts with this firmware.

    A board that finds one of its settings wrong goes back to JK's own for all.
    """
    order, now = heating_order(version), heating_order(values.get("firmware"))
    low, high = (values.get(key) for key in order or ("", ""))
    if low is None or high is None:
        return order is not None and now is not None and order != now
    return low >= high


class Outcome(enum.Enum):
    DONE = "done"  # read back, and it is what was asked
    ACCEPTED = "accepted"  # acknowledged, but the board does not let it be read back
    NOT_SENT = "not_sent"  # this connection may not, or no longer, change anything
    MOVED = "moved"  # no longer the value the person saw: nothing was sent
    INVALID = "invalid"  # breaks a limit with the values the board has now
    REFUSED = "refused"  # by the board, whose value is unchanged
    UNSUPPORTED = "unsupported"  # the board has no such setting or command
    UNCHANGED = "unchanged"  # sent, not refused, and yet the old value is there
    DIFFERENT = "different"  # neither the old value nor the new one
    SENT = "sent"  # a command after which the board has a reason to be silent
    UNKNOWN = "unknown"  # sent, but the board could not be read again
    BROKEN = "broken"  # the firmware was only partly sent
    INCOMPLETE = "incomplete"  # the new firmware runs, but a part of it was never confirmed


@dataclass(frozen=True)
class Change:
    address: int
    key: str
    old: float | str  # what the person was looking at
    new: float | str


# These end with the board restarting or switching off, perhaps before it answers.
SILENT = ("power_off", "restart", "factory_reset", "erase_data")


@dataclass(frozen=True)
class Command:
    address: int
    name: str
    value: int = 1


@dataclass(frozen=True)
class ReadLog:
    address: int


def problem(values: dict, key: str, new: float | str) -> tuple[str, str | None, float | str] | None:
    """What forbids this value: ("range" | "below" | "above", other setting, its value).

    ``values`` are the settings of the board, and its ``firmware``."""
    limits = EDITABLE[key]
    if isinstance(limits, Text):
        fits = limits.shortest <= len(new) <= limits.longest
        plain = new.isascii() and (new.isdigit() if limits.digits else new.isprintable())
        return None if fits and (plain or not new) else ("range", None, new)
    if isinstance(limits, Choice):
        return None if 0 <= new < 128 else ("range", None, new)
    if not limits.low <= new <= limits.high:
        return "range", None, new
    for chain in (*CHAINS, heating_order(values.get("firmware")) or ()):
        for low, high in itertools.pairwise(chain):
            if key == low and values.get(high) is not None and new >= values[high]:
                return "below", high, values[high]
            if key == high and values.get(low) is not None and new <= values[low]:
                return "above", low, values[low]
    return None


def _place(key: str) -> tuple[int, P.Field, int | None]:
    """Table, field and, for one of the grouped switches, its bit."""
    settings = P.TABLES[P.SETTINGS]
    if key.startswith("switch_"):
        return P.SETTINGS, settings["switches"], int(key.removeprefix("switch_"))
    if key.startswith("wire_offset_"):
        first = settings["wire_offsets"]
        at = first.offset + 4 * (int(key.removeprefix("wire_offset_")) - 1)
        return P.SETTINGS, P.Field(at, first.code, first.scale), None
    table = P.SETTINGS if key in settings else P.INFO
    return table, P.TABLES[table][key], None


def span(key: str) -> tuple[int, int, int]:
    """Table, and the whole registers that hold this setting."""
    table, field, _ = _place(key)
    return table, field.offset & ~1, field.offset + field.size + 1 & ~1


def current(values: dict, key: str) -> float | str | None:
    """The value of a setting among those read from a board."""
    if key.startswith("switch_"):
        word = values.get("switches")
        return None if word is None else word >> int(key.removeprefix("switch_")) & 1
    if key.startswith("wire_offset_"):
        offsets = values.get("wire_offsets")
        return None if offsets is None else offsets[int(key.removeprefix("wire_offset_")) - 1]
    return values.get(key)


def read(key: str, raw: bytes) -> float | str:
    """The value of a setting in the registers of its :func:`span`."""
    _, field, bit = _place(key)
    at = field.offset - span(key)[1]
    value = P.decode_field(field, raw[at : at + field.size], ">")
    return value if bit is None else value >> bit & 1


def patched(key: str, raw: bytes, new: float | str) -> bytes:
    """The same registers with this setting changed, and nothing else."""
    _, field, bit = _place(key)
    at = field.offset - span(key)[1]
    if bit is not None:
        word = int.from_bytes(raw, "big")
        new = word | 1 << bit if new else word & ~(1 << bit)
    return raw[:at] + P.encode(field, new, ">") + raw[at + field.size :]


def request(address: int, key: str, registers: bytes) -> bytes:
    """The write that puts these registers in place."""
    table, start, _ = span(key)
    return P.write_request(address, table, start, registers[: P.WRITE_LENGTHS[table][start]])
