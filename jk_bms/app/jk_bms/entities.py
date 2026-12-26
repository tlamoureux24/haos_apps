"""What Home Assistant is given for each battery: descriptions, then values.

Every reading and every setting has an entity. In read only mode the settings
are plain sensors; otherwise they are controls. The two passwords are the only
exception: MQTT messages can be read by every client of the broker, so these
stay on the page of the app.
"""

from __future__ import annotations

import datetime
import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from jkbms_native import changes as C
from jkbms_native import i18n
from jkbms_native import protocol as P
from jkbms_native.model import Bank, Battery

from .texts import tr

RUNTIME, SETTINGS = "runtime", "settings"
MINUTE = 60
LONGEST_STATE = 255
ON, OFF = "ON", "OFF"
DANGEROUS = ("restart", "power_off", "lfp", "li_ion", "lto", "factory_reset", "erase_data")
CALIBRATIONS = {"calibrate_voltage": ("V", 1, 200, 0.001), "calibrate_current": ("A", 0.1, 1200, 0.01)}
PHASES = ("Bulk", "Absorption", "Float")
# device class, unit as Home Assistant writes it
UNITS = {
    "V": ("voltage", "V"), "mV": ("voltage", "mV"), "A": ("current", "A"), "W": ("power", "W"),
    "°C": ("temperature", "°C"), "s": ("duration", "s"), "min": ("duration", "min"), "h": ("duration", "h"),
    "µs": ("duration", "μs"), "Ah": (None, "Ah"), "mΩ": (None, "mΩ"), "%": (None, "%"),
}


@dataclass(frozen=True)
class Entity:
    """One component of a device; ``value`` gives its state."""

    key: str
    platform: str
    name: str
    object_id: str
    value: Callable[[Battery], object] | None = None
    topic: str = RUNTIME
    extra: dict = field(default_factory=dict)
    numbers: dict = field(default_factory=dict)  # for the {n} of the name
    command: str | None = None  # last levels of the command topic

    @property
    def component(self) -> str:
        """Its name in the discovery message: another one when the platform differs."""
        return f"{self.key}_{self.platform}"


def slug(text: str) -> str:
    text = re.sub(r"\(.*?\)", "", text.lower().replace("−", "minus").replace("%", "percent"))
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def measured(unit: str, decimals: int | None = None, state_class: str | None = "measurement") -> dict:
    kind, written = UNITS[unit]
    extra = {"device_class": kind, "unit_of_measurement": written, "state_class": state_class,
             "suggested_display_precision": decimals}
    return {k: v for k, v in extra.items() if v is not None}


def _number(value, decimals: int = 3):
    if value is None or not math.isfinite(value):
        return None
    return round(value, decimals) + 0.0 if isinstance(value, float) else value


def _switch(value) -> str | None:
    return None if value is None else ON if value else OFF


def _minutes(value) -> int | None:
    """Counters that never stop would fill the history of Home Assistant."""
    return None if value is None else int(value) // MINUTE * MINUTE


def _clock(value) -> str | None:
    if not value:
        return None
    when = datetime.datetime(2020, 1, 1) + datetime.timedelta(seconds=value // MINUTE * MINUTE)
    return when.astimezone().isoformat()


def names(bits: list[int], known: dict[int, str], language: str, nothing: str = "No alarm") -> str:
    found = [tr(language, known[b]) if b in known else tr(language, "Unknown alarm (bit {n})", n=b) for b in bits]
    text = ", ".join(found) or tr(language, nothing)  # "None" would mean unknown to Home Assistant
    return text if len(text) <= LONGEST_STATE else text[: LONGEST_STATE - 1] + "…"


def ranges(mask: int, first: int) -> str:
    return i18n.ranges(mask, first)[:LONGEST_STATE] if mask else "–"


def option(names_: str, value: int | None, language: str) -> str | None:
    if value is None:
        return None
    known = i18n.CHOICES[names_]
    if value >= len(known):
        return str(value)
    return tr(language, known[value]) if names_ == "trigger" else f"{value} – {known[value]}"


def options(key: str, battery: Battery, language: str) -> list[str]:
    """The choices the board says it takes, and the one it has."""
    limits = C.EDITABLE[key]
    offered = battery.info.get(limits.offered) if limits.offered else None
    values = {v for v in range(len(i18n.CHOICES[limits.names])) if not offered or offered >> v & 1}
    now = setting(battery, key)
    return [option(limits.names, v, language) for v in sorted(values | ({now} if now is not None else set()))]


def setting(battery: Battery, key: str):
    return C.current(battery.settings | battery.info, key)


def setting_keys(battery: Battery) -> list[tuple[str, str, str]]:
    """(key, name, unit) of each setting, with one offset per cell it has."""
    count = battery.settings.get("cell_count") or 0
    rows = [(key, name, unit) for key, name, unit, _ in i18n.SETTINGS + i18n.NAMING
            if battery.info or key not in P.TABLES[P.INFO]]  # a bus does not carry those
    return rows + [(key, "Connection resistance of cell {n}", unit)
                   for key, _, unit, _ in i18n.OFFSETS[: min(count, P.MAX_CELLS)]]


# -- readings ------------------------------------------------------------------


def _get(key: str, decimals: int = 3) -> Callable[[Battery], object]:
    return lambda b: _number(b.get(key), decimals)


def _on(key: str, bit: int | None = None) -> Callable[[Battery], object]:
    def value(b: Battery):
        raw = b.get(key)
        return _switch(raw if raw is None or bit is None else raw >> bit & 1)
    return value


def _cell(n: int) -> Callable[[Battery], object]:
    return lambda b: _number(dict(b.cells).get(n))


def _wire(n: int) -> Callable[[Battery], object]:
    def value(b: Battery):
        wires = b.get("wire_resistances")
        return None if wires is None else round(1000 * wires[n - 1])
    return value


def _extreme(best: Callable, what: int) -> Callable[[Battery], object]:
    return lambda b: best(b.cells, key=lambda cell: cell[1])[what] if b.cells else None


def _power(sign: int) -> Callable[[Battery], object]:
    return lambda b: None if b.power is None else _number(max(0.0, sign * b.power), 1)


def _reading(key: str, unit: str) -> tuple[Callable[[Battery], object], str, dict]:
    """How a row of the table of other readings becomes a state."""
    def raw(b: Battery):
        return (b.runtime | b.info).get(key)

    def shown(change: Callable) -> Callable[[Battery], object]:
        return lambda b: None if raw(b) is None else change(raw(b))

    if unit == "cell":
        return shown(lambda v: v + 1), "sensor", {}
    if unit == "clock":
        return shown(_clock), "sensor", {"device_class": "timestamp"}
    if unit == "duration" or key in ("uptime", "power_dip"):
        return shown(_minutes), "sensor", measured("s", 0, None)
    if unit in ("wires", "protocols"):
        return shown(lambda v: ranges(v, int(unit == "wires"))), "sensor", {}
    if unit == "text":
        return shown(lambda v: v or "–"), "sensor", {}
    return shown(_number), "sensor", measured(unit) if unit else {}


def _readings(battery: Battery, language: str) -> list[Entity]:
    found: list[Entity] = []

    def add(key, name, value, platform="sensor", object_id=None, numbers=None, **extra):
        found.append(Entity(key, platform, name, object_id or key, value, extra=extra, numbers=numbers or {}))

    for n, _ in battery.cells:
        add(f"cell_voltage_{n}", "Cell voltage {n}", _cell(n), numbers={"n": n}, **measured("V", 3))
    for n, _ in battery.cells:
        add(f"cell_resistance_{n}", "Cell resistance {n}", _wire(n), numbers={"n": n}, **measured("mΩ", 0))
    for key, _ in battery.temperatures:
        value = _get(key, 1)
        if key == "temp_mos":
            add("power_tube_temperature", "MOS temperature", value, **measured("°C", 1))
        else:
            n = int(key[-1])
            add(f"temperature_sensor_{n}", "Temperature {n}", value, numbers={"n": n}, **measured("°C", 1))

    add("state_of_charge", "State of charge", _get("soc"), device_class="battery", **measured("%", 0))
    add("state_of_charge_exact", "State of charge (exact)", lambda b: _number(b.soc, 2), **measured("%", 2))
    add("capacity_remaining", "Remaining", _get("remaining"), **measured("Ah", 2))
    add("capacity_to_charge", "Left to charge", lambda b: _number(b.to_charge), **measured("Ah", 2))
    add("total_battery_capacity", "Capacity", _get("capacity"), **measured("Ah", 0))
    add("total_voltage", "Voltage", _get("voltage"), **measured("V", 2))
    add("current", "Current", _get("current"), **measured("A", 2))
    add("power", "Power", lambda b: _number(b.power, 1), **measured("W", 0))
    add("charging_power", "Charging power", _power(1), **measured("W", 0))
    add("discharging_power", "Discharging power", _power(-1), **measured("W", 0))
    add("min_cell_voltage", "Lowest cell voltage", _extreme(min, 1), **measured("V", 3))
    add("max_cell_voltage", "Highest cell voltage", _extreme(max, 1), **measured("V", 3))
    add("average_cell_voltage", "Average cell voltage", lambda b: _number(b.cell_average), **measured("V", 3))
    add("delta_cell_voltage", "Cell voltage spread", lambda b: _number(b.cell_spread), **measured("V", 3))
    add("min_voltage_cell", "Lowest cell", _extreme(min, 0))
    add("max_voltage_cell", "Highest cell", _extreme(max, 0))
    add("balancing_current", "Balancing current", _get("balance_current"), **measured("A", 2))
    add("charging_cycles", "Cycles", _get("cycles"), state_class="total_increasing")
    add("total_charging_cycle_capacity", "Cycled amp-hours", _get("cycle_capacity"),
        **measured("Ah", 0, "total_increasing"))
    add("state_of_health", "State of health", _get("soh"), **measured("%", 0))
    add("total_runtime", "Total running time", lambda b: _minutes(b.get("total_uptime")),
        **measured("s", 0, "total_increasing"))

    add("problem", "Problem", lambda b: None if b.get("alarms") is None else _switch(b.alarm_bits), "binary_sensor",
        device_class="problem")
    add("alarms", "Alarms", lambda b: None if b.get("alarms") is None else names(b.alarm_bits, i18n.ALARMS, language))
    add("alarms_code", "Alarms (code)", lambda b: None if b.get("alarms") is None else f"0x{b.get('alarms'):08X}",
        entity_category="diagnostic")
    add("warnings", "Warnings",
        lambda b: None if b.get("warnings") is None else names(b.warning_bits, i18n.WARNINGS, language, "No warning"))
    add("fully_charged", "Fully charged", lambda b: None if b.get("alarms") is None else _switch(b.fully_charged),
        "binary_sensor")
    for key, name, field_, bit in (
        ("charging", "Charge allowed", "charge_on", None), ("discharging", "Discharge allowed", "discharge_on", None),
        ("balancing", "Balancing", "balancing", None), ("heating", "Heating", "heating", None),
        ("precharge", "Precharge", "precharge", None), ("charger_plugged", "Charger plugged in", "charger_plugged", None),
        ("parallel_current_limiter", "Parallel current limiter", "limiter_on", None),
        ("buzzer", "Buzzer", "outputs", 0),
    ):
        add(key, name, _on(field_, bit), "binary_sensor")
    for n in (1, 2):
        add(f"dry_contact_{n}", "Dry contact {n}", _on("outputs", n), "binary_sensor", numbers={"n": n})

    def named(key: str, known) -> Callable[[Battery], object]:
        def value(b: Battery):
            raw = b.get(key)
            return tr(language, known[raw]) if raw is not None and raw in range(len(known)) else None
        return value

    for key, name, field_, known in (("charge_phase", "Charge phase", "charge_phase", PHASES),
                                     ("battery_type", "Battery type", "battery_type",
                                      tuple(i18n.BATTERY_TYPES.values()))):
        add(key, name, named(field_, known), device_class="enum", options=[tr(language, k) for k in known])

    add("power_ons", "Power-ons", lambda b: b.info.get("power_ons"), entity_category="diagnostic")
    for key, name, unit, decimals in i18n.READINGS:
        if key in P.TABLES[P.INFO] and not battery.info:
            continue  # a bus does not carry it
        if decimals is None:
            add(key, name, _on(key), "binary_sensor", slug(name), entity_category="diagnostic")
        else:
            value, platform, extra = _reading(key, unit)
            add(key, name, value, platform, slug(name), entity_category="diagnostic", **extra)
    return found


# -- settings ------------------------------------------------------------------


def _setting(battery: Battery, key: str, name: str, unit: str, read_only: bool, language: str) -> Entity:
    limits = C.EDITABLE[key]
    n = {"n": int(key.rpartition("_")[2])} if key.startswith("wire_offset_") else {}
    object_id = slug(name.format(**n)) if n else slug(name)

    def value(b: Battery):
        now = setting(b, key)
        if now is None:
            return None
        if limits is C.SWITCH:
            return _switch(now)
        if isinstance(limits, C.Choice):
            return option(limits.names, now, language)
        return now if isinstance(limits, C.Text) else _number(now)

    def entity(platform: str, **extra) -> Entity:
        category = "diagnostic" if read_only else "config"
        return Entity(key, platform, name, object_id, value, SETTINGS, {"entity_category": category, **extra}, n,
                      None if read_only else f"set/{key}")

    if limits is C.SWITCH:
        return entity("binary_sensor" if read_only else "switch")
    if isinstance(limits, C.Choice):
        return entity("sensor") if read_only else entity("select", options=options(key, battery, language))
    if isinstance(limits, C.Text):
        # min is 0 since a board may well have an empty text, that Home Assistant would refuse to show
        return entity("sensor") if read_only else entity(
            "text", min=0, max=max(limits.longest, len(setting(battery, key) or "")))
    if read_only:
        return entity("sensor", **(measured(unit, limits.decimals, None) if unit else {}))
    return entity("number", min=limits.low, max=limits.high, step=round(10 ** -limits.decimals, 3), mode="box",
                  **(measured(unit, None, None) if unit else {}))


def _commands() -> list[Entity]:
    found = []
    for name, (label, _) in i18n.COMMANDS.items():
        # Home Assistant asks nothing before it presses a button: those that stop the battery or lose its
        # settings are there, but have to be enabled first.
        extra: dict = {"entity_category": "config"} | ({"enabled_by_default": False} if name in DANGEROUS else {})
        if name in CALIBRATIONS:
            unit, low, high, step = CALIBRATIONS[name]
            extra |= {"min": low, "max": high, "step": step, "mode": "box", "enabled_by_default": False}
            found.append(Entity(name, "number", label, slug(label), lambda b: None, SETTINGS,
                                extra | measured(unit, None, None), command=f"command/{name}"))
        else:
            found.append(Entity(name, "button", label, slug(label), extra=extra, command=f"command/{name}"))
    return found


def entities(battery: Battery, read_only: bool, language: str) -> list[Entity]:
    found = _readings(battery, language)
    if battery.settings or battery.info:
        found += [_setting(battery, key, name, unit, read_only, language) for key, name, unit in setting_keys(battery)
                  if key not in C.SECRET and (read_only is False or key not in P.NOT_IN_REPLIES)]
    return found if read_only else found + _commands()


def of_other_mode(read_only: bool) -> dict[str, str]:
    """The components that only the other mode has: name in the discovery message, platform."""
    cells = (1 << P.MAX_CELLS) - 1
    full = Battery(0, {"cells_present": cells, "cell_voltages": [3.3] * P.MAX_CELLS, "sensors": 0xFF,
                       "temp_mos": 1.0, **{f"temp_{n}": 2.0 for n in range(1, 6)}},
                   {"cell_count": P.MAX_CELLS}, {"model": "any"})
    here, there = ({e.component: e.platform for e in entities(full, mode, "en")} for mode in (read_only, not read_only))
    return {component: platform for component, platform in there.items() if component not in here}


def states(found: list[Entity], battery: Battery) -> dict[str, dict]:
    out: dict[str, dict] = {RUNTIME: {}, SETTINGS: {}}
    for entity in found:
        if entity.value is not None:
            out[entity.topic][entity.key] = entity.value(battery)
    return out


def bank_entities() -> list[tuple[str, str, Callable[[Bank], object], dict]]:
    return [
        ("state_of_charge", "State of charge", lambda b: _number(b.soc, 2),
         {"device_class": "battery"} | measured("%", 1)),
        ("capacity_remaining", "Remaining", lambda b: _number(b.remaining), measured("Ah", 2)),
        ("capacity_to_charge", "Left to charge", lambda b: _number(b.to_charge), measured("Ah", 2)),
        ("total_battery_capacity", "Capacity", lambda b: _number(b.capacity), measured("Ah", 0)),
        ("current", "Current", lambda b: _number(b.current), measured("A", 2)),
        ("power", "Power", lambda b: _number(b.power, 1), measured("W", 0)),
        ("total_voltage", "Voltage", lambda b: _number(b.voltage), measured("V", 2)),
    ]
