#!/usr/bin/env python3
"""Validate the Vaultwarden Home Assistant package without dependencies."""

from __future__ import annotations

import hashlib
import pathlib
import re
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED_ASSETS = {
    "icon.png": "06f464e8ef1954f5d055839c38c94ee14fc71c9c1de91785d0708706c0796962",
    "logo.png": "413cba93e78061d1705130cf175e4a911bbfe7fbe05b134e1009f11777907058",
}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def match_one(pattern: str, text: str, label: str) -> str:
    matches = re.findall(pattern, text, flags=re.MULTILINE)
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {label}, found {len(matches)}")
    return matches[0]


def require(items: tuple[str, ...], text: str, label: str) -> None:
    for item in items:
        if item not in text:
            raise RuntimeError(f"Missing {label} invariant: {item}")


def main() -> int:
    upstream = read("upstream_version").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", upstream):
        raise RuntimeError(f"Invalid upstream version: {upstream}")

    dockerfile = read("Dockerfile")
    config = read("config.yaml")
    launcher = read("run.sh")
    apparmor = read("apparmor.txt")

    docker_upstream = match_one(
        r'^ARG VAULTWARDEN_VERSION="([^"]+)"$', dockerfile, "Docker Vaultwarden version")
    docker_package = match_one(
        r'^ARG BUILD_VERSION="([^"]+)"$', dockerfile, "Docker app version")
    config_package = match_one(r'^version: "([^"]+)"$', config, "config app version")
    if docker_upstream != upstream:
        raise RuntimeError(f"Docker version {docker_upstream} != {upstream}")
    if docker_package != config_package or not re.fullmatch(
        rf"{re.escape(upstream)}-\d+", config_package
    ):
        raise RuntimeError(
            f"Package versions must match {upstream}-REVISION: "
            f"Docker={docker_package}, config={config_package}"
        )

    require((
        "FROM docker.io/vaultwarden/server:${VAULTWARDEN_VERSION}-alpine",
        "adduser -S -D -H -u 7277",
    ), dockerfile, "Dockerfile")
    require((
        'slug: "vaultwarden"', "  - aarch64", "  - amd64", "init: false",
        "apparmor: true", "tmpfs: true", "backup: cold",
        "  7277/tcp: 7277", "  - type: ssl\n    read_only: true",
        "  signups_allowed: false",
    ), config, "config")
    for key in (
        "ingress", "host_network", "privileged", "hassio_api", "homeassistant_api",
        "auth_api", "docker_api", "full_access",
    ):
        if re.search(rf"^{key}:", config, flags=re.MULTILINE):
            raise RuntimeError(f"Forbidden config key: {key}")

    require((
        "su-exec vaultwarden:vaultwarden /start.sh",
        "export ROCKET_TLS=",
        'export IP_HEADER="none"',
        'export INVITATIONS_ALLOWED="false"',
        'readonly VAULT_DIR="/data/vaultwarden"',
    ), launcher, "launcher")
    for forbidden in ("ADMIN_TOKEN", "SUPERVISOR_TOKEN", "bashio"):
        if forbidden in launcher + dockerfile:
            raise RuntimeError(f"Forbidden in this package: {forbidden}")

    for capability in (
        "net_admin", "net_raw", "sys_admin", "sys_ptrace", "dac_override", "dac_read_search",
    ):
        if re.search(rf"capability\s+{capability}", apparmor):
            raise RuntimeError(f"Forbidden AppArmor capability: {capability}")
    require(("capability kill,", "capability setuid,"), apparmor, "AppArmor")

    options = set(re.findall(r"^  (\w+):", config.split("\nschema:\n")[1], re.MULTILINE))
    for language in ("en", "fr"):
        translation = read(f"translations/{language}.yaml")
        section = translation.split("network:")[0]
        translated = set(re.findall(r"^  (\w+):", section, re.MULTILINE))
        if translated != options:
            raise RuntimeError(f"{language}.yaml options differ: {translated ^ options}")

    for name in ("README.md", "README.fr.md", "DOCS.md"):
        if "https://github.com/dani-garcia/vaultwarden" not in read(name):
            raise RuntimeError(f"Missing official project link in {name}")

    for filename, expected in EXPECTED_ASSETS.items():
        actual = hashlib.sha256((ROOT / filename).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"Unexpected {filename} checksum: {actual}")

    print(f"Validated Vaultwarden {upstream}, Home Assistant app {config_package}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as err:
        print(f"Validation failed: {err}", file=sys.stderr)
        raise SystemExit(1) from err
