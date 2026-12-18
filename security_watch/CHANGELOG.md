# Changelog

## 0.1.0 - 2026-12-18

- First version. Alert only: the app never stops, reconfigures or updates anything.
- Hourly check of nginx.org advisories (scored with the CVSS of their CVE record), Home Assistant GitHub advisories (Core, Supervisor, OS, Android companion app) and NVD records naming Nginx Proxy Manager.
- An nginx advisory alerts only when the nginx bundled in NPM is affected, its CVSS is at least 7.0 and NPM really uses the affected feature, read from the facts file written by the Nginx Proxy Manager app `2.17.1-3` or later.
- Each alert gives the workaround. Daily reminder while exposed, then a notice when the workaround is applied and when the fix is installed.
- Alert when a source has not answered for one hour, and when it answers again.
- Notifications through the configured `notify` services (phone pushes with high priority) and a Home Assistant persistent notification, in French or English.
