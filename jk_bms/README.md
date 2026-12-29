# JK BMS

Documentation: [English](README.md) | [Français](README.fr.md)

This Home Assistant app reads JK BMS batteries over RS485, through a network
converter, and creates their entities in Home Assistant. If you allow it, it
also changes their settings and sends them commands.

It is an independent project, not affiliated with JK (Jikong).

> **Experimental.** Its reading and writing code comes from
> [JK BMS Native Linux](https://github.com/tlamoureux24/jkbms-native-linux),
> whose README says what was tried on real batteries. With this app, only
> reading was tried on real ones: two PB2A16S20P (firmware 15.39, now 15.41)
> through a Waveshare converter, in read only mode, for 24 hours without any
> visible interruption. Measurements and settings matched those read over Bluetooth.
> No alarm, balancing or full charge happened meanwhile. Changes, commands and
> firmware update were only tried on simulated BMS.

## Requirements

- JK BMS speaking the protocol "JK BMS RS485 Modbus V1.0" (UART1 protocol 1),
  such as the PB series.
- An RS485 to Ethernet converter, one channel per BMS. Each channel is a TCP
  server in transparent mode, at 115200 baud, 8N1. USB adapters are not
  supported.
- The **Mosquitto broker** app and the MQTT integration.

## Read only mode

The **Read only** switch of the Configuration tab is on by default.

| | Read only on | Read only off |
| --- | --- | --- |
| Measurements, settings, log of the BMS | read | read |
| Settings in Home Assistant | sensors | numbers, switches, lists and texts to change |
| Commands (clock, restart, calibration…) | absent | available |
| Firmware update | refused | available from the page |

It is enforced where bytes leave the app, not only on screen: in read only
mode, the only requests that can go out are reads. Restart the app after
turning the switch; Home Assistant then replaces the entities by itself.

## Channels

| Mode | Wired to | What the app does |
| --- | --- | --- |
| `direct` | the RS485 port of one BMS | reads it and, if allowed, changes it |
| `bus` | the line between BMS in parallel | only listens: nothing is ever sent |

A `bus` channel is optional. It cannot give everything, but takes over when the
direct channel of a battery is lost, on the same Home Assistant device.

Only one program may question a BMS at a time. Do not use another one, such as
JK BMS Native Linux or the JK software, on a channel this app is using.

## Installation

1. Install **JK BMS** from this repository.
2. In the Configuration tab, add one entry per channel, for example:

   ```yaml
   read_only: true
   channels:
     - name: Battery A
       host: 192.0.2.22
       port: 4196
       mode: direct
     - name: Battery B
       host: 192.0.2.23
       port: 4196
       mode: direct
     - host: 192.0.2.21
       port: 4196
       mode: bus
   update_interval: 5
   entity_language: en
   log_level: info
   ```

3. Start the app, then open its page. The search for each battery takes about
   ten seconds.

## Configuration

| Option | Default | Purpose |
| --- | --- | --- |
| `read_only` | `true` | On, nothing can be changed in the batteries. |
| `channels` | empty | Channels of the converter: `name` (optional), `host`, `port`, `mode` (`direct` or `bus`). |
| `update_interval` | `5` | Seconds between two updates in Home Assistant, 1 to 60. Alarms are sent at once. |
| `entity_language` | `en` | Language of the entity names: `en` or `fr`. The page follows the browser. |
| `log_level` | `info` | Log verbosity. |

## In Home Assistant

Each battery is a device; a last one gives the total of the batteries, wired in
parallel.

Home Assistant asks for no confirmation when a button is pressed. The buttons
that can cut the power or lose settings (restart, power off, presets for a cell
type, factory reset, erase everything) and the calibrations are therefore
created **disabled**. The page of the app offers them all, with a confirmation.

Every change is checked against the limits JK documents and against the other
settings, sent, then read back from the BMS. A refused change leaves the entity
at its real value, and the reason is in the Activity tab.

## Only in the page

- **The passwords of the BMS**: any MQTT client could read them, so they are
  never published. The page shows them on request, and journals it.
- **The log of the BMS**, read on request.
- **The firmware update.** It has **never been tried on a real BMS** through a
  network converter. If it is interrupted, the BMS may be left without a
  program, and the battery is not protected meanwhile. Isolate the battery
  first, and do not stop or update the app or Home Assistant. A USB adapter
  with JK BMS Native Linux is safer. No firmware is provided.

## Permissions and privacy

- `services: mqtt`: the address and credentials of the broker, given by the
  Supervisor. The app uses neither the Supervisor API beyond that, nor the Home
  Assistant API.
- No open port: the page is reachable through Ingress only, by administrators.
- One process, without shell, capability or temporary file. Its AppArmor
  profile allows Python, the app, `options.json` and its journal, and outgoing
  connections. It refuses everything else.
- Nothing is sent to the Internet.
- `/data/jk_bms.db` keeps the activity: 30 days, 10,000 entries at most. It is
  part of Home Assistant backups.

## Licence

The code in `app/jkbms_native` comes from JK BMS Native Linux and is under the
[EUPL-1.2](app/jkbms_native/LICENSE). The rest is under the licence of this
repository.
