"""Two invented batteries, so the application can be tried with no hardware."""

from __future__ import annotations

import math
import random
import struct
import time

from jkbms_native import firmware as F
from jkbms_native import log as L
from jkbms_native import protocol as P
from jkbms_native.changes import EDITABLE, Limits


def encode(table: int, values: dict, order: str) -> bytes:
    """A whole table payload; the inverse of :func:`protocol.decode`."""
    out = bytearray(293)
    for name, value in values.items():
        f = P.TABLES[table][name]
        out[f.offset : f.offset + f.size] = P.encode(f, value, order)
    return bytes(out)


def native_message(address: int, table: int, values: dict, counter: int = 0) -> bytes:
    """A frame and its acknowledgement, as a board puts them on the bus."""
    frame = P.HEADER + bytes([table, counter & 0xFF]) + encode(table, values, "<")
    frame += bytes([sum(frame) & 0xFF])
    ack = bytes([address, 0x10, 0x16, {1: 0x1E, 2: 0x20, 3: 0x1C}[table], 0, 1])
    return frame + ack + P.crc16(ack)


def _frame(table: int, payload: bytes) -> bytes:
    frame = P.HEADER + bytes([table, 0]) + payload.ljust(293, b"\0")
    return frame + bytes([sum(frame) & 0xFF])


class DemoPack:
    def __init__(self, address: int, capacity: float, remaining: float, amps: float, seed: int):
        self.address, self.capacity, self.amps = address, capacity, amps
        self._remaining, self._t0 = remaining, time.monotonic()
        rng = random.Random(seed)
        self._offsets = [rng.uniform(-0.004, 0.004) for _ in range(16)]
        self._wires = [rng.uniform(0.045, 0.062) for _ in range(16)]
        self._warm = rng.uniform(0, 3)
        self.changed: dict[int, dict] = {P.SETTINGS: {}, P.INFO: {}, P.RUNTIME: {}}
        self.commands: list[tuple[str, int]] = []
        self.loading: bytearray | None = None  # the firmware being received

    def tables(self) -> dict[int, dict]:
        tables = self._tables()
        for table, values in self.changed.items():
            tables[table] |= values
        for state, switch in (("charge_on", "charge_enabled"), ("discharge_on", "discharge_enabled")):
            tables[P.RUNTIME][state] = tables[P.SETTINGS][switch]
        return tables

    def write(self, table: int, start: int, data: bytes) -> int:
        """Take a write as a board does; 0, or the Modbus exception it answers."""
        if P.WRITE_LENGTHS[table].get(start) != len(data):
            return 3 if start in P.WRITE_LENGTHS[table] else P.UNSUPPORTED
        if start in ((0x108, 0x10C, 0x110) if table == P.SETTINGS else (0xD4,)):
            return P.UNSUPPORTED
        if table == P.INFO and len(data) == P.TEXT_WRITTEN:
            data += bytes(4)
        payload = bytearray(encode(table, self.tables()[table], ">"))
        payload[start : start + len(data)] = data
        new = P.decode(table, bytes(payload[start : start + len(data)]), ">", start)
        if table == P.SETTINGS and 0x88 <= start < 0x108:
            new = {"wire_offsets": P.decode(table, bytes(payload), ">")["wire_offsets"]}
        for key, value in new.items():
            limits = EDITABLE.get(key)
            if isinstance(limits, Limits) and not limits.low <= value <= limits.high:
                return 3
        self.changed[table] |= new
        return 0

    def command(self, name: str, value: int) -> tuple[int, bytes]:
        """The Modbus exception, or 0, and what is sent before the answer."""
        self.commands.append((name, value))
        if name == "set_clock":
            self.changed[P.RUNTIME]["clock"] = value
        if name == "calibrate_current" and not value:
            return 3, b""
        if name == "read_records":
            now, out = self.tables()[P.RUNTIME]["clock"], b""
            all_ = [L.RECORD.pack(now - 9000 * (14 - i), 17 + i, 3, 4, 11, 3412, 3391, 5442, -153, 2146, 2800,
                                  24, 19, 27, 0) for i in range(14)]
            for first in range(0, 14, 12):
                part = all_[first : first + 12]
                out += _frame(L.RECORDS, struct.pack("<HB", first, len(part)) + b"".join(part))
            return 0, out
        if name == "read_events":
            log = bytearray(255)
            struct.pack_into("<IB", log, 0, 53, 2)
            for i in range(3, 53):
                struct.pack_into("<IB", log, 5 + 5 * (i % L.SLOTS), 21_000_000 + 9000 * i, 1 + i)
            return 0, _frame(L.EVENTS, bytes(log))
        return 0, b""

    def load(self, data: bytes) -> bytes:
        """The loader that receives a firmware, block by block."""
        out = bytearray()
        self._received += data
        while len(self._received) >= 132:
            if self._received[0] != F.SOH:
                del self._received[0]
                continue
            block = bytes(self._received[:132])
            del self._received[:132]
            good = (block[1] == len(self.loading) // F.BLOCK + 1 & 0xFF and block[2] == block[1] ^ 0xFF
                    and sum(block[3:131]) & 0xFF == block[131])
            if good:
                self.loading += block[3:131]
            out.append(F.ACK if good else F.NAK)
        if self._received[:1] == bytes([F.EOT]):
            image, self.loading = bytes(self.loading), None
            self.received = image
            version = image[0x200:0x210].split(b"\0")[0].decode("ascii", "replace")
            self.changed[P.INFO]["firmware"] = version
        return bytes(out)

    def start_loader(self) -> bytes:
        self.loading, self._received = bytearray(), bytearray()
        return bytes([F.NAK])

    def _tables(self) -> dict[int, dict]:
        elapsed = time.monotonic() - self._t0
        amps = self.amps + 1.5 * math.sin(elapsed / 7 + self.address)
        remaining = min(self.capacity, self._remaining + self.amps * elapsed / 3600)
        cells = [3.336 + o + 0.0004 * math.sin(elapsed / 3 + i) for i, o in enumerate(self._offsets)]
        return {
            P.RUNTIME: {
                "cell_voltages": cells, "cells_present": 0xFFFF, "wire_resistances": self._wires,
                "temp_mos": 24.5 + self._warm, "voltage": sum(cells), "current": amps,
                "temp_1": 19.8 + self._warm, "temp_2": 20.3 + self._warm, "sensors": 0xFF,
                "temp_3": 20.1 + self._warm, "temp_4": 19.6 + self._warm, "temp_5": 24.5 + self._warm,
                "soc": int(100 * remaining / self.capacity), "remaining": remaining,
                "capacity": self.capacity, "cycles": 128, "soh": 100,
                "cycle_capacity": 35_840, "precharge": 0,
                "total_uptime": 21_600_000 + int(elapsed), "charge_on": 1, "discharge_on": 1,
                "balancing": int(self.address == 1), "balance_current": 0.62 * (self.address == 1),
                "published_average": sum(cells) / 16, "published_spread": max(cells) - min(cells),
                "highest_cell": cells.index(max(cells)), "lowest_cell": cells.index(min(cells)),
                "published_power": abs(amps * sum(cells)), "published_voltage": sum(cells),
                "current_factor": 950, "voltage_factor": 3.0, "charge_sensor": 24, "uptime": 1_900_800 + elapsed,
                "clock": int(time.time() - 1_577_836_800 - time.timezone), "log_entries": 31,
                "sleep_left": 86_400,
            },
            P.INFO: {
                "model": "DEMO-16S200A", "hardware": "DEMO", "firmware": "0.0",
                "serial": f"DEMO-{self.address:04d}", "total_runtime": 21_600_000, "power_ons": 9,
                "uart1_protocol": 1, "can_protocol": 4, "uart2_protocol": 15, "rcv_time": 1, "rfv_time": 6,
                "bluetooth_name": f"DEMO {self.address}", "made_on": "260105",
                "bluetooth_password": "1234", "settings_password": "123456",
                "user_data": "Garage", "user_data_2": "Invented",
                "uart1_offered": 0b11, "can_offered": 0b1_0001, "uart2_offered": 0b11,
                "buzzer_trigger": 1, "buzzer_from": 10, "buzzer_until": 15, "agency": 0,
                **{f"dry{n}_{what}": 0 for n in (1, 2) for what in ("trigger", "from", "until")},
                "record_every": 3600,
                "uart_library": 1, "can_library": 1, "emergency_minutes": 30,
            },
            P.SETTINGS: {
                "smart_sleep_v": 3.4, "cell_uvp": 2.8, "cell_uvpr": 2.9, "cell_ovp": 3.6,
                "cell_ovpr": 3.44, "balance_trigger": 0.005, "soc_100_v": 3.45, "soc_0_v": 2.85,
                "cell_rcv": 3.47, "cell_rfv": 3.35, "power_off_v": 2.7, "charge_ocp": 150,
                "charge_ocp_delay": 10, "discharge_ocp": 180, "discharge_ocp_delay": 60,
                "balance_max": 2, "charge_otp": 55, "charge_otpr": 50, "discharge_otp": 60,
                "discharge_otpr": 55, "charge_utp": 2, "charge_utpr": 5, "mos_otp": 90,
                "mos_otpr": 75, "cell_count": 16, "charge_enabled": 1, "discharge_enabled": 1,
                "balance_enabled": 1, "nominal_capacity": self.capacity, "balance_start": 3.4,
                "charge_ocp_release": 60, "discharge_ocp_release": 60, "short_circuit_release": 60,
                "short_circuit_delay": 1500, "wire_offsets": [0.1] * 16 + [0.0] * 16, "device_address": self.address,
                "precharge_time": 5, "current_range": 1500, "switches": 0b10_0101_0000,
                "smart_sleep_hours": 24, "heat_start": 0, "heat_stop": 10,
            },
        }


def demo_packs() -> list[DemoPack]:
    return [DemoPack(1, 280.0, 214.6, 31.0, seed=4), DemoPack(2, 280.0, 209.3, 29.0, seed=11)]


class DemoLink:
    """Boards that answer, and refuse what a real one refuses."""

    def __init__(self, packs: list[DemoPack] | None = None):
        self.packs = {p.address: p for p in packs or demo_packs()}
        self.sent: list[bytes] = []
        self._out = bytearray()

    def write(self, data: bytes) -> None:
        self.sent.append(bytes(data))
        if loading := next((p for p in self.packs.values() if p.loading is not None), None):
            self._out += loading.load(data)
            return
        if not P.crc_ok(data) or data[0] not in self.packs:
            return
        address, function, register, count = struct.unpack(">BBHH", data[:6])
        table = {base: t for t, base in P.TABLE_BASE.items()}.get(register & 0xFE00)
        start = register & 0x1FF
        if function == 0x10 and register & 0xFE00 == P.COMMAND_BASE:
            name = {slot: n for n, (slot, _) in P.COMMANDS.items()}.get(start)
            if name == "update":
                self._out += self.packs[address].start_loader()
                return
            error, before = (self.packs[address].command(name, int.from_bytes(data[7:-2], "big"))
                             if name else (P.UNSUPPORTED, b""))
            self._out += before
            body = bytes([address, 0x90, error]) if error else data[:6]
        elif function == 0x10 and table in (P.SETTINGS, P.INFO):
            error = self.packs[address].write(table, start, data[7:-2])
            body = bytes([address, 0x90, error]) if error else data[:6]
        elif function != 3 or table is None or start % 2 or count > 120 or start + 2 * count > 293:
            body = bytes([address, function | 0x80, 2])
        else:
            payload = encode(table, self.packs[address].tables()[table], ">")
            if table == P.INFO:  # a real board leaves there the end of its previous answer
                payload = payload[:0x107] + b"\x1f" + payload[0x108:]
            body = bytes([address, 3, 2 * count]) + payload[start : start + 2 * count]
        self._out += body + P.crc16(body)

    def read_available(self) -> bytes:
        data, self._out = bytes(self._out), bytearray()
        return data

    def close(self) -> None:
        pass


class DemoBus(DemoLink):
    """The same boards behind a master: they talk, whatever we do."""

    def __init__(self, packs: list[DemoPack] | None = None, every: float = 15.0):
        super().__init__(packs)
        self._every, self._next = every, 0.0

    def write(self, data: bytes) -> None:
        self.sent.append(bytes(data))

    def read_available(self) -> bytes:
        if time.monotonic() < self._next:
            return b""
        self._next = time.monotonic() + self._every
        out = b""
        for pack in self.packs.values():
            for table in (P.RUNTIME, P.SETTINGS):
                out += native_message(pack.address, table, pack.tables()[table])
        return out
