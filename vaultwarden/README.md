# Vaultwarden for Home Assistant

Documentation: [English](README.md) | [Français](README.fr.md)

This app is a thin package around the official
[Vaultwarden](https://github.com/dani-garcia/vaultwarden) Docker image, a
password server compatible with the Bitwarden apps. Vaultwarden is not modified
and is not granted any Home Assistant or Supervisor API access.

It is intended for **LAN or VPN use**. Do not publish its port on the Internet.
No reverse proxy is needed.

The version follows `<Vaultwarden version>-<package revision>`.

## Installation

1. Create a local DNS name, for example `vault.example.com`, pointing to the
   Home Assistant LAN address. VPN clients must use that DNS.
2. Place a certificate trusted by your devices for that name in the Home
   Assistant `ssl` folder. With Let's Encrypt, DNS validation opens no port. If
   `fullchain.pem` and `privkey.pem` already serve another name, use other file
   names.
3. Set **Vault address**, port included: `https://vault.example.com:7277`.
4. Enable **Allow account creation**, start the app, open that address, and
   create your account.
5. **Disable account creation immediately** and restart the app.
6. In the Bitwarden apps, choose a **self-hosted** server on the login screen
   and enter the same address.

The Home Assistant **Open Web UI** button uses the address you browse Home
Assistant with, so the browser may report a certificate name mismatch. Use the
vault address instead.

## Certificate

The app refuses to start when the certificate is missing, expired, or does not
match its key. It checks the files hourly and reloads a renewed certificate by
itself, with an interruption of a few seconds. An incomplete renewal is ignored
and the previous certificate stays in service.

The app does not obtain the certificate. Automate its renewal separately.

## Backups and updates

The vault is stored in the app's private storage (`/data/vaultwarden`) and is
included in Home Assistant backups. The app is stopped during the copy so that
the database stays consistent.

- Encrypt your backups and keep their key **outside the vault**.
- Back up before every update: a new version may change the database, and going
  back then requires restoring the backup.
- Uninstalling the app deletes its vault.

When the server is unreachable, apps that are already logged in keep a read-only
copy. Do not log out during an outage: that erases the copy.

## Security choices

- HTTPS only, unprivileged account, and AppArmor profile;
- official administration page disabled;
- account creation disabled by default, invitations disabled;
- no e-mail or push notifications: a phone receives changes at its next
  synchronization;
- the server downloads icons of saved websites, like the official image. Each
  client can hide these icons.

## Support

See the [official wiki](https://github.com/dani-garcia/vaultwarden/wiki) for
Vaultwarden. Do not report issues with this unofficial server to Bitwarden.
Report packaging issues in
[this repository](https://github.com/tlamoureux24/haos_apps/issues).
