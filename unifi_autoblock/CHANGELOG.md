# Changelog

## 0.6.0

- `ban_ttl_days` now accepts `0` for permanent bans. While it is set to `0`,
  the App never removes an IP from the UniFi list, including IPs banned
  earlier with an expiration date. `expires_at` is then `null` in the
  `unifi_autoblock_ip_banned` event.
- Renew the ban when an expired IP that is still in the UniFi list attacks
  again. The App previously failed with `UniFi expiration verification failed`,
  recorded nothing in the history, and unblocked that IP at the next alert
  from another address.

## 0.5.13

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r1` → `3.54.1-r2`

## 0.5.12

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.54.1-r0` → `3.54.1-r1`

## 0.5.11

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.8.2-r0` → `3.8.3-r0`
  - `pyc` `3.14.10-r2` → `3.14.11-r0`
  - `python3` `3.14.10-r2` → `3.14.11-r0`
  - `python3-ndbm` `3.14.10-r3` → `3.14.11-r0`
  - `python3-pyc` `3.14.10-r2` → `3.14.11-r0`
  - `python3-pycache-pyc0` `3.14.10-r2` → `3.14.11-r0`

## 0.5.10

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `sqlite-libs` `3.53.4-r0` → `3.54.1-r0`

## 0.5.9

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.8.1-r0` → `3.8.2-r0`

## 0.5.8

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `krb5-libs` `1.22.2-r1` → `1.22.3-r0`
  - `libcrypto3` `3.5.9-r0` → `3.5.9-r1`
  - `libexpat` `2.10.0-r0` → `2.11.0-r0`
  - `libssl3` `3.5.9-r0` → `3.5.9-r1`
  - `libxml2` `2.13.9-r2` → `2.13.9-r3`
  - `zlib` `1.3.2-r1` → `1.4-r0`
  - `zstd-libs` `1.5.7-r2` → `1.6.0-r1`

## 0.5.7

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `libffi` `3.5.2-r1` → `3.8.1-r0`
  - `pyc` `3.14.10-r1` → `3.14.10-r2`
  - `python3` `3.14.10-r1` → `3.14.10-r2`
  - `python3-ndbm` added (`3.14.10-r3`)
  - `python3-pyc` `3.14.10-r1` → `3.14.10-r2`
  - `python3-pycache-pyc0` `3.14.10-r1` → `3.14.10-r2`

## 0.5.6

- Rebuild on the current Home Assistant base image to pick up Alpine
  package updates. The App code is unchanged.
  - `alpine-release` `3.24.3-r0` → `3.24.4-r0`
  - `apk-tools` `3.0.8-r0` → `3.0.9-r0`
  - `libapk` `3.0.8-r0` → `3.0.9-r0`
  - `libexpat` `2.9.0-r0` → `2.10.0-r0`
  - `tzdata` `2026e-r0` → `2026f-r0`

## 0.5.5

- Follow the current Home Assistant base image (s6-overlay 3.2.3.2, s6 2.15.1.0,
  s6-rc 0.7.0.0, s6-linux-init 1.2.0.2, execline 2.9.9.2): the AppArmor profile
  now matches the versioned s6 package directories by version pattern while
  keeping every executable name exact, so a routine base update no longer
  breaks startup.
- Read the s6 `user` and `user2` bundles from `/etc/s6-overlay/user-bundles.d`,
  where s6-overlay 3.2.3.2 now defines them, instead of the deprecated
  `/etc/s6-overlay/s6-rc.d` location.

## 0.5.4

- Require either system certificate validation or a configured SHA-256 certificate fingerprint before sending the UniFi API key.
- Verify a pinned self-generated certificate on the established TLS socket before transmitting `X-API-KEY`, and stop with an explicit error when the fingerprint is absent or different.
- Create encrypted API-key data privately from the first byte, keep persistent webhook tokens in mode `0600`, redact reflected API keys from UniFi errors, and document the workflow in French and English.

## 0.5.3

- Complete the HAOS complain-mode audit by analyzing only the events recorded after the 0.5.2 `unifi_autoblock` profile replacement.
- Allow the exact `curl` and `jq` executables used internally by `bashio::addon.port`, inheriting the bounded AppArmor profile instead of entering null learning profiles.
- Disable Python bytecode generation at runtime instead of granting write access to `/app/__pycache__`.
- Restore full AppArmor enforcement with CI invariants for both audit-derived executable paths and the read-only application tree.

## 0.5.2

- Replace broad AppArmor capabilities, file, network and executable-tree permissions with the S6 and Bashio runtime rules validated by UniFi Log Explorer on the current Home Assistant base image.
- Restrict persistent writes to Autoblock's exact state, history, UniFi list backup and encrypted API-key files plus their atomic temporary files.
- Add CI guards against broad AppArmor rules and require every targeted persistent and transient runtime permission.
- Temporarily ship the narrowed profile in AppArmor complain mode for one complete HAOS audit before producing the enforced final profile.

## 0.5.1

- Add Home Assistant panel icon.

## 0.5.0

- Add a read-only Home Assistant Ingress page showing the latest UniFi Autoblock actions in French or English with persistent light/dark theme preferences.
- Persist confirmed `blocked`, `already_present`, and `expired` actions independently in `/data/history.json`, retaining the latest 1000 entries.
- Keep the existing webhook and health listener unchanged on port 37989 while serving Ingress on a separate unpublished port.

## 0.4.9

- Include the IDS/IPS destination IP and port in dry-run, successful-ban, and already-blocked log messages.

## 0.4.8

- Render protected destination ports correctly in the Home Assistant visual configuration editor.
- Keep strict runtime validation for the full TCP/UDP port range (`1` to `65535`).
- Preserve compatibility with existing numeric port lists.

## 0.4.7

- Remove experimental stage now that the validated production workflow is stable.

## 0.4.6

- Add complete French documentation in `README.fr.md`.
- Make the Home Assistant Documentation tab bilingual.

## 0.4.5

- Fire a Home Assistant event named `unifi_autoblock_ip_banned` after a source IP is successfully added to the UniFi blocklist.
- Document Home Assistant Core API access used for local event publishing.

## 0.4.4

- Enable Home Assistant Core API access for badge and rating testing; no runtime notification feature is implemented yet.

## 0.4.3

- Make first-setup fields optional at the Supervisor schema level so Home Assistant can save a blank default configuration.

## 0.4.2

- Fix UniFi API key clearing so the option is kept with an empty value instead of being deleted.

## 0.4.1

- Keep the UniFi API key field visible but empty after local encryption so the key can be re-entered or rotated.
- Make default configuration values blank but valid for Supervisor so resetting to defaults can return the app to a first-setup state.

## 0.4.0

- Encrypt the UniFi API key into local app data and clear it from app configuration after setup.
- Exclude the local UniFi API key decryption key from Home Assistant backups.
- Add Supervisor API access only to clear the stored UniFi API key option after encryption.
- Document that the UniFi API key must be re-entered after restoring without the local decryption key.

## 0.3.19

- Move the webhook port description from static app configuration to translated network strings.

## 0.3.18

- Remove obsolete configuration references from user-facing documentation.

## 0.3.17

- Rewrite README and Home Assistant Documentation tab content to match the current app behavior.
- Document generated webhook secrets, automatic UniFi source filtering, validation rules, and current configuration fields.

## 0.3.16

- Fix the Documentation tab link by using an absolute GitHub README URL.

## 0.3.15

- Switch startup setup logs to English for consistency.
- Move the Home Assistant IP replacement instruction directly below the webhook URL.
- Clarify that `<HOME_ASSISTANT_IP>` must be replaced before using the webhook URL.

## 0.3.14

- Rename destination configuration labels to protected service IPs and ports.
- Remove manual webhook source configuration from the app UI.
- Accept webhook calls only from the UniFi controller host configured in `unifi_base_url`.
- Generate and require a persistent UniFi Alarm Manager Bearer token for webhook calls.

## 0.3.13

- Broaden the AppArmor profile to allow Home Assistant base image startup while keeping AppArmor enabled.

## 0.3.12

- Fix AppArmor profile so the Home Assistant base image S6 init can start.

## 0.3.11

- Use empty strings instead of null defaults for optional auto-detected fields so Supervisor accepts saved configuration.

## 0.3.10

- Improve French configuration translations with accents.
- Clarify that local and non-public IP ranges are ignored automatically without `allowlist_cidrs`.

## 0.3.9

- Fix configuration translation mapping for `verify_ssl` and `allowed_webhook_sources`.
- Clarify `min_severity` and webhook source CIDR descriptions.

## 0.3.8

- Revert AppArmor configuration to boolean form for Supervisor compatibility.

## 0.3.7

- Reference the custom AppArmor profile by name in app configuration.

## 0.3.6

- Add a dedicated AppArmor profile.
- Add app URL metadata, experimental stage, and Supervisor watchdog health check.

## 0.3.5

- Remove rate limiting and arbitrary list-size limiting.
- Save a single overwritten JSON backup of the UniFi traffic matching list before every PUT.
- Document that already-present IPs are not added again.

## 0.3.4

- Require `unifi_base_url` to use HTTPS to protect the UniFi API key in transit.
- Keep `verify_ssl: false` supported for self-signed UniFi certificates.

## 0.3.3

- Remove `webhook_token` from app configuration.
- Always generate and persist the webhook token internally.
- Print the webhook URL on every start, using the configured host port when available.

## 0.3.2

- Remove `webhook_base_url` to keep setup simpler.
- Print a prominent UniFi Alarm Manager webhook URL with the generated token in the logs.

## 0.3.1

- Change default webhook port from 8080 to high port 37989 to reduce add-on port collisions.
- Document that the host port can be changed in the app network settings.

## 0.3.0

- Auto-detect the IPv4 traffic matching list when exactly one exists and no name or ID is configured.
- Generate and persist a webhook token when `webhook_token` is left empty.
- Add optional `webhook_base_url` to print a full Alarm Manager URL in the logs.

## 0.2.0

- Add automatic UniFi site discovery when `unifi_site_id` is empty.
- Add automatic traffic matching list discovery by `traffic_matching_list_name` when `traffic_matching_list_id` is empty.
- Fail safely with actionable logs when multiple sites or duplicate list names are found.

## 0.1.1

- Rename `allowed_ports` to `allowed_destination_ports` for clearer app configuration.
- Document that only public global IPv4 source addresses are blocked.
- Clarify that IPv6 and internal IDS/IPS alerts are ignored.

## 0.1.0

- Initial release.
- Local UniFi Alarm Manager webhook endpoint.
- Strict IDS/IPS event validation.
- Public IPv4-only blocking.
- Existing UniFi traffic matching list update.
- Configurable TTL, dry-run mode, rate limit, allowlist, and webhook source filter.
