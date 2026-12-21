#!/usr/bin/env python3
"""Validate the thin NPM Home Assistant package without third-party modules."""

from __future__ import annotations

import hashlib
import pathlib
import re
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
SEMVER = r"\d+\.\d+\.\d+"
EXPECTED_ASSETS = {
    "icon.png": "59faeaf2ca438f177416490584af465b29fd5b5c9499d895ad999a87e8a9c37c",
    "logo.png": "faf5a1dc594cc1536f6a10761cd599023f076e0f19a9ac6c6b5abdcec461a94d",
}


def match_one(pattern: str, text: str, label: str) -> str:
    matches = re.findall(pattern, text, flags=re.MULTILINE)
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {label}, found {len(matches)}")
    return matches[0]


def main() -> int:
    upstream = (ROOT / "upstream_version").read_text(encoding="utf-8").strip()
    if not re.fullmatch(SEMVER, upstream):
        raise RuntimeError(f"Invalid upstream version: {upstream}")

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    config = (ROOT / "config.yaml").read_text(encoding="utf-8")
    docker_upstream = match_one(r'^ARG NPM_VERSION="([^"]+)"$', dockerfile, "Docker NPM version")
    docker_package = match_one(r'^ARG BUILD_VERSION="([^"]+)"$', dockerfile, "Docker app version")
    # Empty only until the update workflow pins the current version once.
    match_one(r'^ARG NPM_DIGEST="((?:@sha256:[0-9a-f]{64})?)"$', dockerfile, "valid Docker NPM digest")
    match_one(
        r"^FROM docker\.io/jc21/nginx-proxy-manager:(\$\{NPM_VERSION\}\$\{NPM_DIGEST\})$",
        dockerfile,
        "digest-aware official base image",
    )
    config_package = match_one(r'^version: "([^"]+)"$', config, "config app version")
    package_pattern = re.compile(rf"^{re.escape(upstream)}-(\d+)$")

    if docker_upstream != upstream:
        raise RuntimeError(f"Docker NPM version {docker_upstream} != {upstream}")
    if docker_package != config_package or not package_pattern.fullmatch(config_package):
        raise RuntimeError(
            f"Package versions must match {upstream}-REVISION: "
            f"Docker={docker_package}, config={config_package}"
        )

    required_config = (
        'slug: "nginx_proxy_manager"',
        "  - aarch64",
        "  - amd64",
        "init: false",
        "apparmor: true",
        "backup: cold",
        "  80/tcp: 80",
        "  81/tcp: 81",
        "  443/tcp: 443",
    )
    for item in required_config:
        if item not in config:
            raise RuntimeError(f"Missing config invariant: {item}")

    if re.search(r"^webui:", config, flags=re.MULTILINE):
        raise RuntimeError("webui must stay disabled to avoid generating an external admin URL")

    entrypoint = (ROOT / "entrypoint.sh").read_text(encoding="utf-8")
    if "/data/letsencrypt" not in entrypoint or "exec /init" not in entrypoint:
        raise RuntimeError("Entrypoint no longer guarantees persistent Let's Encrypt data")

    # Log rotation: the logrotate state must survive container recreation.
    if "mkdir -p /data/logrotate" not in entrypoint:
        raise RuntimeError("The entrypoint must create /data/logrotate")
    if "ln -s /data/logrotate /var/lib/logrotate" not in dockerfile:
        raise RuntimeError("The logrotate state must be kept in /data/logrotate")

    # Security Watch facts: written in the background, never blocking NPM.
    if "/usr/local/bin/ha-npm-info-loop &" not in entrypoint:
        raise RuntimeError("The NPM facts writer must run in the background")
    if entrypoint.index("ha-npm-info-loop &") > entrypoint.index("exec /init"):
        raise RuntimeError("The NPM facts writer must start before exec /init")
    loop = (ROOT / "npm_info_loop.sh").read_text(encoding="utf-8")
    if "npm_info.js || true" not in loop:
        raise RuntimeError("A failed NPM facts write must never stop the loop")
    writer = (ROOT / "npm_info.js").read_text(encoding="utf-8")
    if '"/share/security_watch"' not in writer:
        raise RuntimeError("npm_info.js must write in /share/security_watch")
    if "  - type: share\n    read_only: false\n" not in config:
        raise RuntimeError("Missing read-write /share map for npm_info.json")
    ignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for item in ("!npm_info.js", "!npm_info_loop.sh"):
        if item not in ignore:
            raise RuntimeError(f"Missing {item} in .dockerignore")
    for line in (
        "COPY npm_info_loop.sh /usr/local/bin/ha-npm-info-loop",
        "COPY npm_info.js /usr/local/lib/ha-npm-info/npm_info.js",
    ):
        if line not in dockerfile:
            raise RuntimeError(f"Missing Dockerfile line: {line}")

    for filename, expected in EXPECTED_ASSETS.items():
        actual = hashlib.sha256((ROOT / filename).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"Unexpected {filename} checksum: {actual}")

    print(f"Validated NPM {upstream}, Home Assistant app {config_package}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as err:
        print(f"Validation failed: {err}", file=sys.stderr)
        raise SystemExit(1) from err
