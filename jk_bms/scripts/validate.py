#!/usr/bin/env python3
"""Validate the JK BMS repository and AppArmor invariants."""

from __future__ import annotations

from pathlib import Path
import ast
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
errors: list[str] = []


def text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


for filename in (
    "Dockerfile", ".dockerignore", "apparmor.txt", "README.md", "README.fr.md", "DOCS.md", "CHANGELOG.md",
    "icon.png", "logo.png", "translations/en.yaml", "translations/fr.yaml", "app/jkbms_native/LICENSE",
):
    if not (ROOT / filename).is_file():
        errors.append(f"missing {filename}")
if errors:
    sys.exit("\n".join(errors))

config, dockerfile, apparmor = text("config.yaml"), text("Dockerfile"), text("apparmor.txt")

for invariant in (
    'slug: "jk_bms"', "apparmor: true", "init: false", "ingress: true", "panel_admin: true",
    "  - mqtt:need", "\noptions:\n  read_only: true\n", "\nschema:\n  read_only: bool\n",
):
    if invariant not in config:
        errors.append(f"missing config invariant: {invariant!r}")
for forbidden in (
    "ports:", "webui:", "privileged:", "host_network:", "full_access:", "hassio_api:", "homeassistant_api:",
    "devices:", "uart:", "usb:", "map:", "auth_api:", "docker_api:",
):
    if re.search(rf"^{forbidden}", config, re.MULTILINE):
        errors.append(f"config must not declare {forbidden}")

if re.findall(r"^COPY .*$", dockerfile, re.MULTILINE) != ["COPY app /app"]:
    errors.append("only the app directory may be copied into the image")
if re.search(r"apk add[^\n]*[a-z0-9]=", dockerfile):
    errors.append("Alpine packages must not be pinned: they follow the base image")
if 'ENTRYPOINT ["/usr/bin/python3", "-m", "jk_bms"]' not in dockerfile:
    errors.append("the app must be the only process: the AppArmor profile allows no other program")
if 'PYTHONDONTWRITEBYTECODE="1"' not in dockerfile:
    errors.append("runtime must not write Python bytecode inside /app")

# The profile is short enough to be compared as a whole: any new permission is
# a decision, to be written here too.
if "profile jk_bms flags=(attach_disconnected,mediate_deleted) {" not in apparmor:
    errors.append("the AppArmor profile must run in enforce mode")
if "\nabi <abi/3.0>,\n" not in apparmor:
    errors.append("the AppArmor profile must declare abi <abi/3.0>, or its network rules are not enforced")
allowed = {
    "network inet stream", "network inet dgram",
    "signal (receive) peer=unconfined", "signal (receive) peer=runc", "signal (receive) peer=crun",
    "/usr/bin/python3.[0-9]* mr", "/{usr/,}lib/ld-musl-*.so.1 mr", "/{usr/,}lib/lib*.so* mr", "/usr/lib/ r",
    "/usr/lib/python3.[0-9]*/ r", "/usr/lib/python3.[0-9]*/** r", "/usr/lib/python3.[0-9]*/**.so mr",
    "/app/ r", "/app/** r",
    "/data/ r", "/data/options.json r", "/data/jk_bms.db rwk", "/data/jk_bms.db-journal rw",
    "/etc/hosts r", "/etc/resolv.conf r", "/etc/ssl/openssl.cnf r", "/etc/ssl/certs/ca-certificates.crt r",
    "/usr/share/zoneinfo/** r", "@{PROC}/sys/vm/overcommit_memory r", "/dev/null rw", "/dev/urandom r",
}
rules = {line.strip().rstrip(",") for line in apparmor.split("{\n", 1)[1].splitlines()
         if line.strip() and not line.strip().startswith("#") and line.strip() != "}"}
for rule in sorted(rules - allowed):
    errors.append(f"unexpected AppArmor rule: {rule}")
for rule in sorted(allowed - rules):
    errors.append(f"missing AppArmor rule: {rule}")
if re.findall(r"^ *#?include.*$", apparmor, re.MULTILINE) != ["#include <tunables/global>"]:
    errors.append("the AppArmor profile must not include any abstraction")

# Nothing but the standard library, the MQTT client and the app itself; no other program is ever started.
# (serial: the USB link of the shared code, imported only when used, which the app never does)
known = set(sys.stdlib_module_names) | {"paho", "serial", "jk_bms", "jkbms_native"}
for path in sorted((ROOT / "app").rglob("*.py")):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                 else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
        for name in names:
            top = name.split(".")[0]
            if top not in known or top in {"subprocess", "multiprocessing", "ctypes", "pty"}:
                errors.append(f"{path.relative_to(ROOT)}: unexpected import: {name}")


def keys(document: str) -> list[str]:
    return re.findall(r"^ *([a-z_0-9]+):(?=\s|$)", document, re.MULTILINE)


if keys(text("translations/en.yaml")) != keys(text("translations/fr.yaml")):
    errors.append("translations/en.yaml and translations/fr.yaml must have the same keys in the same order")
options = re.findall(r"^  ([a-z_]+):", config.split("\nschema:\n", 1)[1], re.MULTILINE)
for language in ("en", "fr"):
    translated = re.findall(r"^  ([a-z_]+):$", text(f"translations/{language}.yaml"), re.MULTILINE)
    if translated != options:
        errors.append(f"translations/{language}.yaml keys {translated} != schema {options}")

version = re.search(r'^version: "([^"]+)"$', config, re.MULTILINE)
if not version or f"## {version[1]} " not in text("CHANGELOG.md"):
    errors.append("CHANGELOG.md must describe the config.yaml version")

if errors:
    print("\n".join(f"ERROR: {error}" for error in errors))
    raise SystemExit(1)
print("JK BMS validation passed")
