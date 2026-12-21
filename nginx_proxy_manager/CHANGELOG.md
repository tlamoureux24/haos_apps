# Changelog

## 2.17.1-4 - 2026-12-21

- Fix log rotation: access and error logs in `/data/logs` were never rotated and grew without limit. Home Assistant recreates the container at every start, including after each cold backup, which erased the date of the last rotation, so the weekly rotation was never due. That state is now kept in `/data/logrotate`.
- The first rotation happens about one week after this update. The official rules are unchanged: weekly rotation, compressed, 4 access logs and 10 error logs kept.
- The official NPM image and its features are unchanged.

## 2.17.1-3 - 2026-12-18

- Write `/share/security_watch/npm_info.json` every 5 minutes for the new Security Watch app: NPM, OpenResty and nginx versions, compiled nginx modules, and the names of the nginx features the running configuration uses (directive names, `on`/`off` switches, `listen` parameters, variable names). Directive values are never written.
- Map Home Assistant `/share` read-write for that file only. NPM data stays in `/data`.
- The writer runs in the background and never blocks or stops NPM. The official NPM image and its features are unchanged.

## 2.17.1-2 - 2026-12-12

- Pin the rebuilt official Nginx Proxy Manager `2.17.1` image by its multi-architecture digest `sha256:d2af7b6fd844a03d20a4db93d0ec78391d66a87d71682ea84865bbb2493ad7de`.
- Upstream republished the `2.17.1` tag on 2026-12-10 from the same source commit `89c43f56`, on its rebuilt `nginx-full` base image. That base moves OpenResty from `1.31.8.1` to `1.31.9.1`, which includes the upstream NGINX HTTP/2 security fixes.

## 2.17.1-1 - 2026-11-19

- Update the official Nginx Proxy Manager image from `2.17.0` to `2.17.1`.
- Pin the image by its multi-architecture digest `sha256:04a9d0835560b9719ab577275f84fe1f713298a1c1e2bdefa034b87f10e062e1`.
- Reset the Home Assistant package revision to `1`.

## 2.17.0-2 - 2026-11-13

- Pin the rebuilt official Nginx Proxy Manager `2.17.0` image by its multi-architecture digest `sha256:91277490a919c792aa73b8d291af1ca84d32be74df988e543137976515763534`.
- Upstream republished the `2.17.0` tag on 2026-11-13 from the same source commit `5c8aec9b`, after rebuilding its `nginx-full` base image with a build-only fix (retry of the Lua SSL download).

## 2.17.0-1 - 2026-11-12

- Update the official Nginx Proxy Manager image from `2.16.0` to `2.17.0`.
- Pin the image by its multi-architecture digest `sha256:9cdfebbcbb6a70b84c538e6e39862c5d627171e5f4ea4bfda933f7643e3640a4`.
- Reset the Home Assistant package revision to `1`.

## 2.16.0-2 - 2026-11-07

- Pin the official Nginx Proxy Manager `2.16.0` image by its multi-architecture digest `sha256:4393e642e233e5efd5adeb7f10918d4aaea71c9ed875b94190273fc8e87f9594`.
- The upstream image content is unchanged.

## 2.16.0-1 - 2026-09-25

- Update the official Nginx Proxy Manager image from `2.15.1` to `2.16.0`.
- Reset the Home Assistant package revision to `1`.

## 2.15.1-2

- Remove the Home Assistant web UI shortcut because `[HOST]` can resolve to the
  external Home Assistant domain and expose a misleading port 81 URL.
- Keep NPM administration explicitly accessible through the Home Assistant LAN
  address or a trusted VPN only.
- Allow package-only revision increments while keeping the NPM version pinned.

## 2.15.1-1

- Package the official Nginx Proxy Manager `2.15.1` image for Home Assistant.
- Persist the NPM database and configuration in `/data`.
- Persist `/etc/letsencrypt` as `/data/letsencrypt` across app updates and restarts.
- Expose the standard NPM ports 80, 81 and 443 without Home Assistant Ingress.
- Add bilingual English/French documentation and network labels.
- Add automatic stable upstream release detection, validation and version updates.
- Validate the exact NPM API version and fresh-install setup state during CI smoke tests.
