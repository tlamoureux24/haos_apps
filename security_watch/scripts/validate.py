#!/usr/bin/env python3
"""Validate Security Watch repository and AppArmor invariants."""

from __future__ import annotations

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
errors: list[str] = []
config = (ROOT / "config.yaml").read_text(encoding="utf-8")
dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
launcher = (ROOT / "run.sh").read_text(encoding="utf-8")
apparmor = (ROOT / "apparmor.txt").read_text(encoding="utf-8")
source = (ROOT / "security_watch.py").read_text(encoding="utf-8")

for invariant in (
    'slug: "security_watch"', "apparmor: true", "init: false",
    "hassio_api: true", "homeassistant_api: true",
    "  - type: share\n    read_only: true\n",
):
    if invariant not in config:
        errors.append(f"missing config invariant: {invariant!r}")
for forbidden in ("ingress:", "ports:", "webui:", "privileged:", "host_network:", "read_only: false"):
    if forbidden in config:
        errors.append(f"config must not declare {forbidden} (alert-only app, no web page)")
for filename in (
    "Dockerfile", ".dockerignore", "run.sh", "apparmor.txt", "README.md", "README.fr.md",
    "DOCS.md", "CHANGELOG.md", "security_watch.py", "icon.png", "logo.png",
    "translations/en.yaml", "translations/fr.yaml",
):
    if not (ROOT / filename).is_file():
        errors.append(f"missing {filename}")
if re.search(r"^COPY\s+(?:tests|\.)", dockerfile, re.MULTILINE):
    errors.append("development tests must not be copied into the runtime image")
if re.search(r"apk add[^\n]*=|^\s+[a-z0-9-]+=[0-9]", dockerfile, re.MULTILINE):
    errors.append("Alpine packages must not be pinned: they follow the base image")
if not launcher.startswith("#!/usr/bin/with-contenv bashio\n"):
    errors.append("launcher must preserve the s6 environment through Bashio")
if 'export PYTHONDONTWRITEBYTECODE="1"' not in launcher:
    errors.append("runtime must not write Python bytecode inside /app")

# Stdlib only: no dependency to pin or to break with the base image.
for line in re.findall(r"^(?:import|from)\s+([a-zA-Z_][\w.]*)", source, re.MULTILINE):
    if line.split(".")[0] not in {
        "__future__", "datetime", "html", "json", "logging", "os", "re", "sys", "time",
        "urllib", "dataclasses", "pathlib", "typing",
    }:
        errors.append(f"unexpected import: {line}")
# Alert only: the app must never stop, restart or reconfigure anything.
for forbidden in ("/stop", "/restart", "/options", "/update", "/uninstall", '"DELETE"'):
    if forbidden in source:
        errors.append(f"alert-only app must not call {forbidden}")

for broad_rule in (
    "  capability,", "  file,", "  network,", "/bin/** ix,", "/usr/bin/** ix,",
    "/run/{,**} rwk,", "/data/** rwk,", "/share/** r", "/share/** w", "/share/security_watch/** w",
):
    if broad_rule in apparmor:
        errors.append(f"AppArmor retains broad rule: {broad_rule.strip()}")
if "profile security_watch flags=(attach_disconnected,mediate_deleted) {" not in apparmor:
    errors.append("the AppArmor profile must run in enforce mode")
if "complain" in apparmor:
    errors.append("the AppArmor profile must not return to complain mode")
for rule in (
    "network inet stream,", "network inet6 stream,", "network inet dgram,", "network inet6 dgram,",
    "/data/ rw,", "/data/options.json r,", "/data/state.json rwlk,", "/data/state.json.tmp rwlk,",
    "/share/security_watch/ r,", "/share/security_watch/npm_info.json r,",
    "/init rix,", "/usr/bin/python3 ix,", "/run.sh rix,", "deny /dev/tty rw,",
):
    if rule not in apparmor:
        errors.append(f"missing AppArmor rule: {rule}")
if re.search(r"/app/\*\* (?:r?w)", apparmor):
    errors.append("AppArmor must keep the application tree read-only")

translations = {}
for language in ("en", "fr"):
    text = (ROOT / "translations" / f"{language}.yaml").read_text(encoding="utf-8")
    translations[language] = re.findall(r"^  ([a-z_]+):$", text, re.MULTILINE)
options = re.findall(r"^  ([a-z_]+):", config.split("\nschema:\n", 1)[1], re.MULTILINE)
for language, keys in translations.items():
    if keys != options:
        errors.append(f"translations/{language}.yaml keys {keys} != schema {options}")

version = re.search(r'^version: "([^"]+)"$', config, re.MULTILINE)
changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
if not version or f"## {version[1]} " not in changelog:
    errors.append("CHANGELOG.md must describe the config.yaml version")

if errors:
    print("\n".join(f"ERROR: {error}" for error in errors))
    raise SystemExit(1)
print("Security Watch validation passed")
