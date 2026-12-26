"""What travels on a JK BMS RS485 bus, and how to read it.

Two dialects share the wire and carry the same three tables:

* **Modbus RTU reads** (function 0x03). A table's registers are addressed by
  byte offset, at most 120 registers per read, numbers big-endian.
* **Native frames**, which a master BMS broadcasts and its slaves answer with:
  ``55 AA EB 90``, table number, counter, 293 payload bytes, one checksum byte.
  Numbers are little-endian. An 8-byte Modbus acknowledgement follows, and it
  is the only thing that says which address the frame came from.

Writes (function 0x10) go to the settings, to a few fields of the information
table, and to command registers at 0x1600 that cannot be read. A 15.41 board
takes a write only if it names one entry of its own list, at its exact length:
``WRITE_LENGTHS`` and ``COMMANDS`` are that list.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

SETTINGS, RUNTIME, INFO = 1, 2, 3
TABLE_BASE = {SETTINGS: 0x1000, RUNTIME: 0x1200, INFO: 0x1400}

HEADER = b"\x55\xaa\xeb\x90"
PAYLOAD_OFFSET = 6
FRAME_LEN = 300
ACK_LEN = 8
REQUEST_LEN = 11
MAX_CELLS = 32


@dataclass(frozen=True)
class Field:
    offset: int
    code: str  # struct code, "s" for text, "m" for a row of bits, lowest byte first
    scale: float = 1.0
    count: int = 1

    @property
    def size(self) -> int:
        return self.count if self.code in "sm" else struct.calcsize(self.code) * self.count


MILLI, TENTH = 0.001, 0.1

TABLES: dict[int, dict[str, Field]] = {
    RUNTIME: {
        "cell_voltages": Field(0x00, "H", MILLI, MAX_CELLS),
        "cells_present": Field(0x40, "I"),
        # What the board works out itself; the application does its own sums.
        "published_average": Field(0x44, "H", MILLI),
        "published_spread": Field(0x46, "H", MILLI),
        "highest_cell": Field(0x48, "B"),  # counted from 0
        "lowest_cell": Field(0x49, "B"),
        "wire_resistances": Field(0x4A, "H", MILLI, MAX_CELLS),
        "temp_mos": Field(0x8A, "h", TENTH),
        "wire_alarms": Field(0x8C, "I"),
        "voltage": Field(0x90, "i", MILLI),
        "published_power": Field(0x94, "I", MILLI),  # never signed
        "current": Field(0x98, "i", MILLI),
        "temp_1": Field(0x9C, "h", TENTH),
        "temp_2": Field(0x9E, "h", TENTH),
        "alarms": Field(0xA0, "I"),
        "balance_current": Field(0xA4, "h", MILLI),
        "balancing": Field(0xA6, "B"),
        "soc": Field(0xA7, "B"),
        "remaining": Field(0xA8, "I", MILLI),
        "capacity": Field(0xAC, "I", MILLI),
        "cycles": Field(0xB0, "I"),
        "cycle_capacity": Field(0xB4, "I", MILLI),
        "soh": Field(0xB8, "B"),
        "precharge": Field(0xB9, "B"),
        "user_alarm": Field(0xBA, "H"),
        "total_uptime": Field(0xBC, "I"),  # over the life of the board
        "charge_on": Field(0xC0, "B"),
        "discharge_on": Field(0xC1, "B"),
        "warnings": Field(0xC2, "H"),
        "discharge_ocp_left": Field(0xC4, "H"),
        "discharge_scp_left": Field(0xC6, "H"),
        "charge_ocp_left": Field(0xC8, "H"),
        "charge_scp_left": Field(0xCA, "H"),
        "cell_uvp_left": Field(0xCC, "H"),
        "cell_ovp_left": Field(0xCE, "H"),
        "sensors": Field(0xD0, "B"),
        "heating": Field(0xD1, "B"),
        "emergency_left": Field(0xD4, "H"),
        "current_factor": Field(0xD6, "H"),
        "charge_sensor": Field(0xD8, "H"),
        "discharge_sensor": Field(0xDA, "H"),
        "voltage_factor": Field(0xDC, "f"),
        "charge_pwm": Field(0xE0, "H"),
        "discharge_pwm": Field(0xE2, "H"),
        "published_voltage": Field(0xE4, "H", 0.01),
        "heating_current": Field(0xE6, "h", MILLI),
        "relay": Field(0xE8, "B"),
        "acc": Field(0xE9, "B"),
        "special_charger": Field(0xEA, "B"),
        "startup_code": Field(0xEB, "B"),
        "c_minus": Field(0xEC, "B"),
        "processor_id": Field(0xED, "B"),
        "charger_plugged": Field(0xEF, "B"),
        "uptime": Field(0xF0, "I", TENTH),  # since it last started
        "power_dip": Field(0xF4, "I", TENTH),
        # Highest first, whatever JK's document says. On a board with four
        # probes the fifth repeats temp_mos: see Battery.temperatures.
        "temp_5": Field(0xF8, "h", TENTH),
        "temp_4": Field(0xFA, "h", TENTH),
        "temp_3": Field(0xFC, "h", TENTH),
        "clock": Field(0x100, "I"),  # seconds since 2020-01-01, as set on the board
        "log_entries": Field(0x104, "I"),
        "sleep_left": Field(0x108, "I"),
        "limiter_on": Field(0x10C, "B"),
        "battery_type": Field(0x10D, "B"),
        "charge_phase_time": Field(0x110, "H"),
        "charge_phase": Field(0x112, "B"),
        "outputs": Field(0x113, "B"),
    },
    # Past 0x108 a 15.39 board answers with leftovers of the settings table:
    # nothing there can be trusted. At 0x5B sits a four-digit code whose start
    # is overwritten by the end of the serial number, so it is left out.
    INFO: {
        "model": Field(0x00, "s", count=15),
        "hardware": Field(0x10, "s", count=8),
        "firmware": Field(0x18, "s", count=8),
        "total_runtime": Field(0x20, "I"),
        "power_ons": Field(0x24, "I"),
        "bluetooth_name": Field(0x28, "s", count=16),
        "bluetooth_password": Field(0x38, "s", count=16),
        "made_on": Field(0x48, "s", count=8),
        "serial": Field(0x50, "s", count=11),
        "user_data": Field(0x60, "s", count=16),
        "settings_password": Field(0x70, "s", count=16),
        "user_data_2": Field(0x80, "s", count=16),
        "commands_offered": Field(0x90, "m", count=32),
        "agency": Field(0xB0, "H"),
        "uart1_protocol": Field(0xB2, "B"),
        "can_protocol": Field(0xB3, "B"),
        "uart1_offered": Field(0xB4, "m", count=4),
        "hardware_option": Field(0xB8, "s", count=12),
        "can_offered": Field(0xC4, "m", count=4),
        "uart2_protocol": Field(0xD4, "B"),
        "uart2_offered": Field(0xD5, "m", count=4),
        "buzzer_trigger": Field(0xE4, "B"),
        "dry1_trigger": Field(0xE5, "B"),
        "dry2_trigger": Field(0xE6, "B"),
        "uart_library": Field(0xE7, "B"),
        "buzzer_from": Field(0xE8, "i"),
        "buzzer_until": Field(0xEC, "i"),
        "dry1_from": Field(0xF0, "i"),
        "dry1_until": Field(0xF4, "i"),
        "dry2_from": Field(0xF8, "i"),
        "dry2_until": Field(0xFC, "i"),
        "record_every": Field(0x100, "i"),
        "rcv_time": Field(0x104, "B", TENTH),
        "rfv_time": Field(0x105, "B", TENTH),
        "can_library": Field(0x106, "B"),
        "emergency_minutes": Field(0x107, "B"),
    },
    SETTINGS: {
        "smart_sleep_v": Field(0x00, "I", MILLI),
        "cell_uvp": Field(0x04, "I", MILLI),
        "cell_uvpr": Field(0x08, "I", MILLI),
        "cell_ovp": Field(0x0C, "I", MILLI),
        "cell_ovpr": Field(0x10, "I", MILLI),
        "balance_trigger": Field(0x14, "I", MILLI),
        "soc_100_v": Field(0x18, "I", MILLI),
        "soc_0_v": Field(0x1C, "I", MILLI),
        "cell_rcv": Field(0x20, "I", MILLI),
        "cell_rfv": Field(0x24, "I", MILLI),
        "power_off_v": Field(0x28, "I", MILLI),
        "charge_ocp": Field(0x2C, "I", MILLI),
        "charge_ocp_delay": Field(0x30, "I"),
        "charge_ocp_release": Field(0x34, "I"),
        "discharge_ocp": Field(0x38, "I", MILLI),
        "discharge_ocp_delay": Field(0x3C, "I"),
        "discharge_ocp_release": Field(0x40, "I"),
        "short_circuit_release": Field(0x44, "I"),
        "balance_max": Field(0x48, "I", MILLI),
        "charge_otp": Field(0x4C, "i", TENTH),
        "charge_otpr": Field(0x50, "i", TENTH),
        "discharge_otp": Field(0x54, "i", TENTH),
        "discharge_otpr": Field(0x58, "i", TENTH),
        "charge_utp": Field(0x5C, "i", TENTH),
        "charge_utpr": Field(0x60, "i", TENTH),
        "mos_otp": Field(0x64, "i", TENTH),
        "mos_otpr": Field(0x68, "i", TENTH),
        "cell_count": Field(0x6C, "I"),
        "charge_enabled": Field(0x70, "I"),
        "discharge_enabled": Field(0x74, "I"),
        "balance_enabled": Field(0x78, "I"),
        "nominal_capacity": Field(0x7C, "I", MILLI),
        "short_circuit_delay": Field(0x80, "I"),
        "balance_start": Field(0x84, "I", MILLI),
        "wire_offsets": Field(0x88, "I", MILLI, MAX_CELLS),
        "device_address": Field(0x108, "I"),
        "precharge_time": Field(0x10C, "I"),
        "current_range": Field(0x110, "I", MILLI),
        "switches": Field(0x114, "H"),
        "heat_start": Field(0x116, "b"),
        "heat_stop": Field(0x117, "b"),
        "smart_sleep_hours": Field(0x118, "B"),
    },
}

SERIAL_SPAN = (0x50, 0x5C)

# Byte ranges fetched over Modbus: (start, end, required). A board whose table
# is shorter refuses the optional ones, which only leaves those fields unknown.
SPANS: dict[int, list[tuple[int, int, bool]]] = {
    RUNTIME: [(0x00, 0x8A, True), (0x8A, 0xFE, True), (0x100, 0x114, False)],
    INFO: [
        (0x00, 0x60, True), (0x60, 0x90, False), (0x90, 0xB2, False),
        (0xB2, 0xE4, False), (0xE4, 0xF4, False), (0xF4, 0x108, False),
    ],
    SETTINGS: [(0x00, 0x88, True), (0x88, 0x108, False), (0x108, 0x11A, False)],
}


class ProtocolError(Exception):
    """No answer, a damaged one, or a refusal."""

    def __init__(self, message: str, refused: bool = False, code: int = 0):
        super().__init__(message)
        self.refused, self.code = refused, code


# Boards leave this byte as it was in their send buffer when a master reads the table: what arrives is
# a leftover of the previous answer.
NOT_IN_REPLIES = ("emergency_minutes",)


def crc16(data: bytes) -> bytes:
    """CRC-16/MODBUS, in the order it goes on the wire."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc.to_bytes(2, "little")


def crc_ok(message: bytes) -> bool:
    return len(message) > 2 and crc16(message[:-2]) == message[-2:]


def decode_field(f: Field, raw: bytes, order: str):
    if f.code == "s":
        return raw.split(b"\0", 1)[0].decode("ascii", "replace").strip()
    if f.code == "m":
        return int.from_bytes(raw, "little")
    values = [
        v if f.scale == 1.0 else round(v * f.scale, 3)
        for v in struct.unpack(f"{order}{f.count}{f.code}", raw)
    ]
    return values if f.count > 1 else values[0]


def decode(table: int, payload: bytes, order: str, start: int = 0) -> dict:
    """Decode every field wholly inside ``payload``, which begins at ``start``."""
    return {
        name: decode_field(f, payload[f.offset - start : f.offset - start + f.size], order)
        for name, f in TABLES[table].items()
        if f.offset >= start and f.offset - start + f.size <= len(payload)
    }


def encode(field: Field, value, order: str) -> bytes:
    """The bytes of one field; the inverse of :func:`decode`."""
    if field.code == "s":
        return value.encode("ascii").ljust(field.count, b"\0")
    if field.code == "m":
        return value.to_bytes(field.count, "little")
    many = list(value) if field.count > 1 else [value]
    many += [0] * (field.count - len(many))
    numbers = (v if field.code == "f" else round(v / field.scale) for v in many)
    return struct.pack(f"{order}{field.count}{field.code}", *numbers)


# --- Modbus reads -----------------------------------------------------------


def read_request(address: int, table: int, start: int, end: int) -> bytes:
    body = struct.pack(">BBHH", address, 3, TABLE_BASE[table] + start, (end - start) // 2)
    return body + crc16(body)


def read_reply_length(start: int, end: int) -> int:
    return 5 + end - start


def parse_read_reply(address: int, size: int, reply: bytes) -> bytes:
    if len(reply) < 5:
        raise ProtocolError("no answer")
    if reply[0] != address:
        raise ProtocolError("answer from another address")
    if reply[1] == 0x83 and crc_ok(reply[:5]):
        raise ProtocolError(f"refused, Modbus exception {reply[2]}", refused=True, code=reply[2])
    if reply[1] != 3 or reply[2] != size or len(reply) < 5 + size:
        raise ProtocolError("incomplete answer")
    if not crc_ok(reply[: 5 + size]):
        raise ProtocolError("damaged answer")
    return reply[3 : 3 + size]


# --- Modbus writes ----------------------------------------------------------

TEXT_WRITTEN = 12  # of the 16 bytes of a text, the rest is filled with zeros
WRITE_LENGTHS: dict[int, dict[int, int]] = {
    SETTINGS: dict.fromkeys(range(0x00, 0x114, 4), 4) | dict.fromkeys((0x114, 0x116, 0x118), 2),
    INFO: dict.fromkeys((0x28, 0x38, 0x60, 0x70, 0x80), TEXT_WRITTEN) | {0x48: 8}
    | dict.fromkeys((0xB0, 0xB2, 0xD4, 0xE4, 0xE6, 0x104, 0x106), 2)
    | dict.fromkeys(range(0xE8, 0x104, 4), 4),
}
COMMAND_BASE = 0x1600
# Register, and how many bytes it takes. The board reads the number of the
# four-byte ones and of nothing else: writing anything to 0x04 switches it off.
COMMANDS = {
    "calibrate_voltage": (0x00, 4),  # in mV
    "power_off": (0x04, 2),
    "calibrate_current": (0x06, 4),  # in mA, no sign
    "li_ion": (0x0A, 2),
    "lfp": (0x0C, 2),
    "lto": (0x0E, 2),
    "emergency": (0x10, 2),  # starts it, or stops it
    "set_clock": (0x12, 4),  # in s since 2020
    "restart": (0x16, 2),
    "factory_reset": (0x18, 2),
    "erase_data": (0x1A, 2),
    "read_records": (0x22, 2),
    "read_events": (0x24, 2),
    "update": (0x26, 2),  # restarts into the loader, which erases the firmware
}
WRITE_REPLY_LEN = 8
UNSUPPORTED = 2  # Modbus exception: the board has no such setting


def _write(address: int, register: int, data: bytes) -> bytes:
    body = struct.pack(">BBHHB", address, 0x10, register, len(data) // 2, len(data)) + data
    return body + crc16(body)


def write_request(address: int, table: int, start: int, data: bytes) -> bytes:
    if WRITE_LENGTHS.get(table, {}).get(start) != len(data):
        raise ValueError(f"table {table} takes no {len(data)} bytes at {start:#x}")
    return _write(address, TABLE_BASE[table] + start, data)


def command_request(address: int, name: str, value: int = 1) -> bytes:
    slot, size = COMMANDS[name]
    return _write(address, COMMAND_BASE + slot, value.to_bytes(size, "big"))


def check_write_reply(request: bytes, reply: bytes) -> None:
    """Raise unless the board says it took the write."""
    if len(reply) >= 5 and reply[0] == request[0] and reply[1] == 0x90 and crc_ok(reply[:5]):
        raise ProtocolError(f"refused, Modbus exception {reply[2]}", refused=True, code=reply[2])
    if reply[:6] != request[:6] or not crc_ok(reply[:WRITE_REPLY_LEN]):
        raise ProtocolError("no clear answer")


# --- Listening --------------------------------------------------------------


@dataclass(frozen=True)
class Heard:
    """One complete native frame, and the address it came from."""

    address: int
    table: int
    values: dict


def frame_ok(frame: bytes) -> bool:
    return (
        len(frame) == FRAME_LEN
        and frame.startswith(HEADER)
        and sum(frame[:-1]) & 0xFF == frame[-1]
    )


class Listener:
    """Turns whatever is heard on the bus into frames, without ever sending.

    A frame whose sender cannot be established is dropped: showing one
    battery's numbers under another's name is worse than showing nothing.
    """

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.bytes_heard = 0
        self.master_seen = False

    def feed(self, data: bytes) -> list[Heard]:
        self.bytes_heard += len(data)
        self._buffer += data
        found = []
        while True:
            at = self._buffer.find(HEADER)
            if at < 0:
                self._look_for_requests(bytes(self._buffer))
                del self._buffer[: -(REQUEST_LEN + len(HEADER))]
                return found
            if at:
                self._look_for_requests(bytes(self._buffer[:at]))
                del self._buffer[:at]
            if len(self._buffer) < FRAME_LEN + ACK_LEN:
                return found
            frame = bytes(self._buffer[:FRAME_LEN])
            ack = bytes(self._buffer[FRAME_LEN : FRAME_LEN + ACK_LEN])
            if not frame_ok(frame):
                del self._buffer[: len(HEADER)]
                continue
            self.master_seen = True
            if not (ack[1:3] == b"\x10\x16" and ack[0] <= 15 and crc_ok(ack)):
                del self._buffer[:FRAME_LEN]
                continue
            del self._buffer[: FRAME_LEN + ACK_LEN]
            if frame[4] in TABLES:
                payload = frame[PAYLOAD_OFFSET:-1]
                found.append(Heard(ack[0], frame[4], decode(frame[4], payload, "<")))

    def _look_for_requests(self, data: bytes) -> None:
        """Notice a master calling its slaves, even if none of them answers."""
        at = data.find(b"\x10\x16")
        while at >= 1 and not self.master_seen:
            self.master_seen = crc_ok(data[at - 1 : at - 1 + REQUEST_LEN]) and (
                len(data) >= at - 1 + REQUEST_LEN
            )
            at = data.find(b"\x10\x16", at + 1)
