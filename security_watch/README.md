# Security Watch

Documentation: [English](README.md) | [Français](README.fr.md)

This Home Assistant app watches published security advisories and alerts you
when a **serious** vulnerability affects **your** installation, with what to do
about it. It only alerts: it never stops, reconfigures or updates anything.

## What it watches

| Source | Covers | Serious when |
| --- | --- | --- |
| [nginx.org advisories](https://nginx.org/en/security_advisories.html) | the nginx bundled in Nginx Proxy Manager (OpenResty `X.Y.Z.N` bundles nginx `X.Y.Z`) | CVSS ≥ 7.0, from the CVE record on cve.org |
| [Home Assistant advisories](https://github.com/home-assistant/core/security/advisories) | Home Assistant Core, Supervisor and OS, and the Android companion app | severity high or critical |
| [NVD](https://nvd.nist.gov/) records naming Nginx Proxy Manager | Nginx Proxy Manager itself (it publishes no GitHub advisories) | CVSS ≥ 7.0 |

Every hour by default, the app reads the three sources and compares them with
the installed versions, read from the Supervisor and from the Nginx Proxy
Manager app.

### Only what really affects you

An nginx advisory alerts only if all three are true:

1. the nginx version bundled in NPM is in the affected range;
2. its CVSS score is 7.0 or more (an advisory without a published score counts
   as serious);
3. NPM really uses the affected feature, for example `http2 on` for an HTTP/2
   flaw, or a configured Stream for a stream module flaw.

The Nginx Proxy Manager app (`2.17.1-3` or later) writes the facts needed for
point 3 to `/share/security_watch/npm_info.json`: versions, compiled modules
and the names of the nginx features in use, never their values. A flaw in the
nginx core, or in a feature the app cannot read, always counts as used.

A Home Assistant advisory alerts when the installed version is in the affected
range. HA advisories often give ranges as free text: when it cannot be read,
the app sends one "check it" notice for an advisory published in the last 30
days.

The Android companion app version is not visible to Home Assistant (the device
`sw_version` is the Android version). A serious Android advisory published in
the last 30 days therefore sends one notice telling you which version fixes it.
iOS advisories are ignored.

## Messages

| When | Message |
| --- | --- |
| You become exposed | Alert with the advisory, your version, the workaround and the fixed version |
| Still exposed after 24 h | Daily reminder |
| The workaround is applied (for example HTTP/2 unticked) | "No longer exposed", and you stay informed until the fix |
| NPM is stopped | "No longer exposed": the flaw can no longer be reached from the Internet |
| The fixed version is installed | "Fixed", with "you can turn HTTP/2 back on" or "you can start NPM again" when it applies |
| A source has not answered for 1 h | "Source silent": what it publishes is no longer watched |
| The source answers again | "Source back" |

When a flaw has no switch to turn off (nginx core, Home Assistant without a
fix), the alert advises stopping Nginx Proxy Manager until the fix; a VPN to
your home network stays available meanwhile.

A serious Home Assistant **Core** flaw advises updating at once and, until
then, stopping Nginx Proxy Manager: Home Assistant is reached from the
Internet through NPM, so stopping it closes that access while the update
waits. A stopped NPM counts as the workaround: reminders stop, and the "fixed"
notice tells you to start NPM again. Supervisor and OS flaws only advise the
update. The app never stops NPM itself.

An advisory that does not affect you is only logged. Each advisory alerts once
and its state is kept in `/data/state.json`, so a restart does not repeat
alerts. A message that could not be sent on any channel is sent again at the
next check.

## Installation

1. Update the **Nginx Proxy Manager** app to `2.17.1-3` or later, so that it
   writes its facts file.
2. Install **Security Watch** from this repository.
3. Set the notification services, then start the app.

## Configuration

| Option | Default | Purpose |
| --- | --- | --- |
| `notify_services` | empty | `notify` services without the `notify.` prefix, for example `mobile_app_galaxy_s25` and `gmail`. `mobile_app_*` pushes are sent with high priority. |
| `persistent_notification` | `true` | Also create a Home Assistant notification. |
| `language` | `fr` | Language of the alerts: `fr` or `en`. |
| `check_interval_minutes` | `60` | Check interval. |
| `source_alert_minutes` | `60` | Alert after a source has been silent this long. |
| `reminder_hours` | `24` | Reminder interval while exposed. |
| `min_cvss` | `7.0` | Minimum CVSS for nginx and NPM. |
| `min_github_severity` | `high` | Minimum severity for Home Assistant advisories. |
| `npm_app_slug` | empty | Nginx Proxy Manager app slug; empty uses the one installed from the same repository as this app. |
| `log_level` | `info` | Log verbosity. |

The app has no web page: everything is in its log, with one summary line per
check and one line per notification.

## Permissions and privacy

- `hassio_api`: read the Core, Supervisor and OS versions, its own slug and the
  state of the Nginx Proxy Manager app, through `.../info` calls only. The app
  makes no other Supervisor call.
- `homeassistant_api`: call `notify` and `persistent_notification`.
- `/share`: read-only, for the NPM facts file. The AppArmor profile allows
  only that file.
- Outbound HTTPS to nginx.org, cveawg.mitre.org, api.github.com and
  services.nvd.nist.gov. No data about your installation is sent: the app only
  downloads public advisories.
- No secret is needed or stored.

## Limits

- The app depends on the advisories being published: it cannot see a flaw
  before its disclosure.
- Matching versions and features is automatic; read the advisory before
  acting on an alert.
- The NVD rate limit without an API key (5 requests per 30 seconds) is well
  above one request per hour.
