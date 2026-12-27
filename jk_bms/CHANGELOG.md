# Changelog

## 0.1.1 - 2026-12-27

- The watchdog of Home Assistant no longer fills the log with `ConnectionResetError`. These errors had no effect on the measurements, but hid the useful messages.

## 0.1.0 - 2026-12-26

- First version, experimental. Reads JK BMS batteries over RS485 through a network converter: measurements, settings, names, protocols and the log of the BMS.
- **Read only** switch in the Configuration tab, on by default. Turned off, settings and commands become available on the BMS wired directly.
- Entities created in Home Assistant through MQTT discovery, one device per battery and one for the whole bank, with names in English or French.
- Web page through Ingress, for administrators, in English and French: batteries, settings, commands, log of the BMS, firmware update and activity journal.
- The line between the BMS (bus) is only listened to: nothing is ever sent on it.
- Runs as a single process under an enforcing AppArmor profile, without any shell, capability, Supervisor API or Home Assistant API permission.
