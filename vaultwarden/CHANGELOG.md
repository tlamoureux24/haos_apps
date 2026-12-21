# Changelog

## 1.38.0-1 - 2026-12-21

- Package the official Vaultwarden 1.38.0 image as a Home Assistant app.
- Serve HTTPS directly with a certificate from the Home Assistant `ssl` folder,
  and reload it automatically after renewal.
- Run as an unprivileged account, without the administration page, with account
  creation disabled by default and cold backups.
