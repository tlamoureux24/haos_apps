# Changelog

## 0.1.5 - 2026-12-31

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r1` → `3.54.1-r2`

## 0.1.4 - 2026-12-29

- With an update interval of 1 second, each battery was still read every 2 seconds. It is now read, sent to Home Assistant and shown on the page every second. The batteries are read at the same time, each on its own channel. With a longer interval they are still read every 2 seconds, so that alarms are not delayed.
- A reading could be left out now and then when sending to Home Assistant.

## 0.1.3 - 2026-12-29

- Firmware update: when the BMS refused the last block of the file and never confirmed it afterwards, the app could announce a success although the end of the firmware was missing. It now says that the file is incomplete and must be installed again. Found in a trial on a simulated BMS.

## 0.1.2 - 2026-12-29

- The firmware window says when an update will make the BMS lose all its settings. This always happens between 15.39 and 15.41: the first wants the heating to start above the temperature at which it stops, the second below it, and a BMS that finds one wrong setting when it starts replaces them all.
- The two heating temperatures can only be set in the order the firmware of the BMS accepts.
- When settings, commands or the log are locked, the page gives the exact reason, with the time left if it is only a matter of waiting.

## 0.1.1 - 2026-12-27

- The watchdog of Home Assistant no longer fills the log with `ConnectionResetError`. These errors had no effect on the measurements, but hid the useful messages.

## 0.1.0 - 2026-12-26

- First version, experimental. Reads JK BMS batteries over RS485 through a network converter: measurements, settings, names, protocols and the log of the BMS.
- **Read only** switch in the Configuration tab, on by default. Turned off, settings and commands become available on the BMS wired directly.
- Entities created in Home Assistant through MQTT discovery, one device per battery and one for the whole bank, with names in English or French.
- Web page through Ingress, for administrators, in English and French: batteries, settings, commands, log of the BMS, firmware update and activity journal.
- The line between the BMS (bus) is only listened to: nothing is ever sent on it.
- Runs as a single process under an enforcing AppArmor profile, without any shell, capability, Supervisor API or Home Assistant API permission.
