# Changelog

## 0.1.3 - 2026-12-31

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r1` → `3.54.1-r2`

## 0.1.2 - 2026-12-18

- A serious Home Assistant Core flaw now advises updating at once and, until then, stopping Nginx Proxy Manager to cut access from the Internet (VPN still available). Before, the workaround was only "update", which leaves Home Assistant reachable through NPM until the update is done.
- A stopped NPM counts as the workaround for Core flaws: one "NPM stopped" notice, no more reminders, and the "fixed" notice adds "you can start NPM again". The same hint is added when an nginx flaw is fixed while NPM was stopped.
- Supervisor and OS flaws still advise the update only. The app still never stops NPM itself.

## 0.1.1 - 2026-12-18

- Read the Nginx Proxy Manager state without listing the installed apps, which the Supervisor refuses to this app (HTTP 403). NPM is now looked up in the same repository as Security Watch (`/addons/self/info`, then `/addons/<prefix>_nginx_proxy_manager/info`); `npm_app_slug` still overrides it. Before, NPM always counted as running, so "NPM stopped: no longer exposed" could not be sent.

## 0.1.0 - 2026-12-18

- First version. Alert only: the app never stops, reconfigures or updates anything.
- Hourly check of nginx.org advisories (scored with the CVSS of their CVE record), Home Assistant GitHub advisories (Core, Supervisor, OS, Android companion app) and NVD records naming Nginx Proxy Manager.
- An nginx advisory alerts only when the nginx bundled in NPM is affected, its CVSS is at least 7.0 and NPM really uses the affected feature, read from the facts file written by the Nginx Proxy Manager app `2.17.1-3` or later.
- Each alert gives the workaround. Daily reminder while exposed, then a notice when the workaround is applied and when the fix is installed.
- Alert when a source has not answered for one hour, and when it answers again.
- Notifications through the configured `notify` services (phone pushes with high priority) and a Home Assistant persistent notification, in French or English.
