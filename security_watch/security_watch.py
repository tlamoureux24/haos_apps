#!/usr/bin/env python3
"""Security Watch: alert when a serious published vulnerability affects this
Home Assistant installation or its Nginx Proxy Manager, and say what to do.

Sources, checked every hour by default:
- nginx.org security advisories, scored with the CVSS of their CVE record
  (cve.org), for the nginx core bundled in NPM's OpenResty;
- GitHub security advisories of home-assistant/core, which also cover the
  Supervisor, Home Assistant OS and the Android companion app;
- NVD CVE records that name Nginx Proxy Manager.

The app only alerts. It never stops, reconfigures or updates anything.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

PRODUCT = "Security Watch"
APP_VERSION = os.environ.get("BUILD_VERSION") or "dev"
DATA_DIR = Path(os.environ.get("SECURITY_WATCH_DATA", "/data"))
OPTIONS_FILE = DATA_DIR / "options.json"
STATE_FILE = DATA_DIR / "state.json"
NPM_INFO_FILE = Path(os.environ.get("SECURITY_WATCH_NPM_INFO", "/share/security_watch/npm_info.json"))
SUPERVISOR_URL = os.environ.get("SUPERVISOR_URL", "http://supervisor")
USER_AGENT = f"haos-security-watch/{APP_VERSION} (+https://github.com/tlamoureux24/haos_apps)"

NGINX_ADVISORIES_URL = "https://nginx.org/en/security_advisories.html"
CVE_RECORD_URL = "https://cveawg.mitre.org/api/cve/{cve}"
GITHUB_ADVISORIES_URL = (
    "https://api.github.com/repos/home-assistant/core/security-advisories?per_page=100&state=published"
)
NVD_NPM_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=nginx%20proxy%20manager"

HTTP_TIMEOUT = 30
RETRY_DELAYS = (120, 300)  # seconds between attempts inside one check
NPM_INFO_MAX_AGE = dt.timedelta(minutes=30)  # NPM refreshes it every 5 minutes
RECENT_ADVISORY = dt.timedelta(days=30)  # Android / unknown-range advisories
SEVERITY_RANK = {"low": 1, "medium": 2, "moderate": 2, "high": 3, "critical": 4}

log = logging.getLogger("security_watch")


# --------------------------------------------------------------------------
# Logging and time


class LocalFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        stamp = dt.datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="seconds")
        return f"{stamp} [{PRODUCT}] {record.levelname}: {record.getMessage()}"


def setup_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(LocalFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


def now() -> dt.datetime:
    return dt.datetime.now().astimezone()


def parse_time(value: Any) -> dt.datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


# --------------------------------------------------------------------------
# Versions

VERSION_TOKEN = re.compile(r"\d+(?:\.\d+)*")


def version_tuple(text: str | None) -> tuple[int, ...] | None:
    """'2026.12.4-full' -> (2026, 12, 4); None when no version is present."""
    if not text:
        return None
    match = VERSION_TOKEN.search(str(text))
    if not match:
        return None
    parts = [int(part) for part in match.group(0).split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def version_text(version: tuple[int, ...] | None) -> str:
    return ".".join(str(part) for part in version) if version else "?"


# --- nginx.org: "Vulnerable: 1.9.5-1.31.8" / "Not vulnerable: 1.31.9+, 1.30.7+"


def nginx_affected(version: tuple[int, ...], vulnerable: str, not_vulnerable: str) -> bool | None:
    """True/False, or None when the ranges cannot be read."""
    in_range = False
    readable = False
    for part in (item.strip() for item in vulnerable.split(",")):
        if not part or part.lower() == "none":
            readable = True
            continue
        if part.lower() == "all":
            readable = in_range = True
            continue
        bounds = part.split("-")
        low = version_tuple(bounds[0])
        high = version_tuple(bounds[-1])
        if low is None or high is None:
            continue
        readable = True
        if low <= version <= high:
            in_range = True
    if not readable:
        return None
    if not in_range:
        return False
    for part in (item.strip() for item in not_vulnerable.split(",")):
        if not part.endswith("+"):
            continue
        fixed = version_tuple(part[:-1])
        if fixed and version[: len(fixed) - 1] == fixed[:-1] and version >= fixed:
            return False
    return True


def nginx_fixed_in(not_vulnerable: str) -> str:
    fixed = [part.strip().rstrip("+") for part in not_vulnerable.split(",") if part.strip().endswith("+")]
    return ", ".join(fixed) if fixed else "?"


# --- GitHub advisories: "< 2026.6.0", "<= 17.1", "≤ 2026.5.2", "2025.02 to 2026.01"


MONTH = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.IGNORECASE)


def github_affected(version: tuple[int, ...], vulnerable: str | None, patched: str | None) -> bool | None:
    if MONTH.search(f"{vulnerable or ''} {patched or ''}"):
        return None  # dates, not versions
    patched_version = None
    if patched and not re.search(r"\bn/?a\b", patched, re.IGNORECASE):
        patched_version = version_tuple(patched)
    text = (vulnerable or "").replace("≤", "<=").replace("≥", ">=").strip()
    lower: tuple[int, ...] | None = None
    upper: tuple[int, ...] | None = None
    upper_inclusive = False
    for clause in (item.strip() for item in text.split(",")):
        to_range = re.fullmatch(r"(\S+)\s+to\s+(\S+)", clause)
        bound = re.fullmatch(r"(<=|<|>=|>|=)?\s*(\S+)", clause)
        if to_range:
            lower, upper, upper_inclusive = version_tuple(to_range[1]), version_tuple(to_range[2]), True
        elif bound and version_tuple(bound[2]) is not None:
            operator, value = bound[1] or "=", version_tuple(bound[2])
            if operator in ("<", "<="):
                upper, upper_inclusive = value, operator == "<="
            elif operator in (">", ">="):
                lower = value
            elif clause and clause[-1] != "<":
                lower = upper = value
                upper_inclusive = True
    if patched_version is not None:
        if version >= patched_version:
            return False
        return not (lower is not None and version < lower)
    if upper is None:
        return None
    if lower is not None and version < lower:
        return False
    return version <= upper if upper_inclusive else version < upper


# --- NVD descriptions: "before 2.11.3", "through 2.16.0", "versions 2.9.14 through 2.15.1"


def npm_affected_from_cve(version: tuple[int, ...], cve: dict[str, Any]) -> bool | None:
    for configuration in cve.get("configurations") or []:
        for node in configuration.get("nodes") or []:
            for match in node.get("cpeMatch") or []:
                if "nginx_proxy_manager" not in match.get("criteria", ""):
                    continue
                start = version_tuple(match.get("versionStartIncluding"))
                end_excluding = version_tuple(match.get("versionEndExcluding"))
                end_including = version_tuple(match.get("versionEndIncluding"))
                parts = match.get("criteria", "").split(":")
                exact = version_tuple(parts[5]) if len(parts) > 5 and parts[5] not in ("*", "-") else None
                if start and version < start:
                    continue
                if end_excluding:
                    return version < end_excluding
                if end_including:
                    return version <= end_including
                if exact:
                    return version == exact
    text = description(cve)
    span = re.search(r"(\d+\.\d+\.\d+)\s+(?:through|to)\s+(?:v)?(\d+\.\d+\.\d+)", text)
    if span:
        return version_tuple(span[1]) <= version <= version_tuple(span[2])
    before = re.search(r"\bbefore\s+v?(\d+\.\d+\.\d+)", text)
    if before:
        return version < version_tuple(before[1])
    through = re.search(r"\b(?:through|up to)\s+v?(\d+\.\d+\.\d+)", text)
    if through:
        return version <= version_tuple(through[1])
    single = re.search(r"\bv(\d+\.\d+\.\d+)\b", text)
    if single:
        return version == version_tuple(single[1])
    return None


NPM_SUBJECT = re.compile(
    r"^(?:jc21(?:\.com)?\s+)?nginx proxy manager\b"
    r"|\b(?:in|of)\s+(?:the\s+)?(?:jc21\s+)?nginx proxy manager\b"
    r"|\bnginx proxy manager\s+(?:v?\d|versions?\b|before\b|through\b|up to\b|prior\b)",
    re.IGNORECASE,
)


def is_npm_cve(cve: dict[str, Any]) -> bool:
    """The CVE is about NPM itself, not a product that merely mentions it."""
    criteria = json.dumps(cve.get("configurations") or [])
    return "nginx_proxy_manager" in criteria or bool(NPM_SUBJECT.search(description(cve)))


def description(cve: dict[str, Any]) -> str:
    for item in cve.get("descriptions") or []:
        if item.get("lang") == "en":
            return item.get("value", "")
    return ""


def best_cvss(metrics: Any) -> float | None:
    """Highest CVSS base score among the v3.x and v4 metrics of a record."""
    scores: list[float] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key.lower().startswith("cvss") and key.lower() != "cvssv2" and isinstance(value, dict):
                    data = value.get("cvssData", value)
                    score = data.get("baseScore") if isinstance(data, dict) else None
                    if isinstance(score, (int, float)) and str(data.get("version", "3")) != "2.0":
                        scores.append(float(score))
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(metrics)
    return max(scores) if scores else None


# --------------------------------------------------------------------------
# nginx features used by NPM


@dataclass(frozen=True)
class Feature:
    key: str
    label: dict[str, str]
    mitigation: dict[str, str] | None  # None: no switch, only stopping NPM helps
    used: Callable[[dict[str, Any]], bool] | None  # None: always used


def _directive_on(name: str) -> Callable[[dict[str, Any]], bool]:
    return lambda config: "on" in (config.get("directives", {}).get(name) or [])


def _directive(name: str) -> Callable[[dict[str, Any]], bool]:
    return lambda config: name in config.get("directives", {})


def _listen(parameter: str) -> Callable[[dict[str, Any]], bool]:
    return lambda config: parameter in (config.get("listen_parameters") or [])


def _block(name: str) -> Callable[[dict[str, Any]], bool]:
    return lambda config: name in (config.get("blocks") or [])


def _variable(name: str) -> Callable[[dict[str, Any]], bool]:
    return lambda config: name in (config.get("variables") or [])


def _remove_directive(name: str) -> dict[str, str]:
    return {
        "fr": f"retirer la directive « {name} » de la configuration avancée de tes hôtes NPM",
        "en": f"remove the `{name}` directive from the advanced configuration of your NPM hosts",
    }


# Ordered: the first pattern found in the advisory title wins.
FEATURES: list[tuple[re.Pattern[str], Feature]] = [
    (re.compile(r"http/3|quic", re.I), Feature(
        "http3", {"fr": "HTTP/3", "en": "HTTP/3"},
        {"fr": "désactiver HTTP/3 (QUIC)", "en": "disable HTTP/3 (QUIC)"},
        lambda c: _listen("quic")(c) or _directive_on("http3")(c))),
    (re.compile(r"http/2|\bhttp2\b", re.I), Feature(
        "http2", {"fr": "HTTP/2", "en": "HTTP/2"},
        {"fr": "décocher « HTTP/2 Support » dans l'onglet SSL de tes hôtes proxy NPM",
         "en": "untick “HTTP/2 Support” in the SSL tab of your NPM proxy hosts"},
        lambda c: _directive_on("http2")(c) or _listen("http2")(c))),
    (re.compile(r"mp4", re.I), Feature(
        "mp4", {"fr": "module mp4", "en": "mp4 module"}, _remove_directive("mp4"), _directive("mp4"))),
    # NPM always writes its own resolver directive: no switch to turn off.
    (re.compile(r"resolver", re.I), Feature(
        "resolver", {"fr": "résolveur DNS", "en": "DNS resolver"}, None, _directive("resolver"))),
    (re.compile(r"\bmail\b|smtp|imap|pop3", re.I), Feature(
        "mail", {"fr": "proxy mail", "en": "mail proxy"}, _remove_directive("mail"), _block("mail"))),
    (re.compile(r"\bstream\b", re.I), Feature(
        "stream", {"fr": "flux TCP/UDP (streams)", "en": "TCP/UDP streams"},
        {"fr": "désactiver tes « Streams » NPM", "en": "disable your NPM “Streams”"},
        lambda c: (c.get("npm_hosts") or {}).get("stream", 0) > 0)),
    (re.compile(r"underscores_in_headers", re.I), Feature(
        "underscores_in_headers", {"fr": "underscores_in_headers", "en": "underscores_in_headers"},
        _remove_directive("underscores_in_headers"), _directive_on("underscores_in_headers"))),
    (re.compile(r"ssl_early_data|early data", re.I), Feature(
        "ssl_early_data", {"fr": "TLS early data", "en": "TLS early data"},
        _remove_directive("ssl_early_data"), _directive_on("ssl_early_data"))),
    (re.compile(r"proxy protocol", re.I), Feature(
        "proxy_protocol", {"fr": "PROXY protocol", "en": "PROXY protocol"},
        {"fr": "désactiver le PROXY protocol", "en": "disable the PROXY protocol"}, _listen("proxy_protocol"))),
    (re.compile(r"try_files", re.I), Feature(
        "try_files", {"fr": "alias + try_files", "en": "alias + try_files"}, _remove_directive("try_files"),
        lambda c: _directive("try_files")(c) and _directive("alias")(c))),
    (re.compile(r"\$document_root", re.I), Feature(
        "document_root", {"fr": "$document_root", "en": "$document_root"},
        {"fr": "ne plus utiliser $document_root", "en": "stop using $document_root"}, _variable("document_root"))),
    (re.compile(r"ocsp", re.I), Feature(
        "ocsp", {"fr": "OCSP", "en": "OCSP"}, _remove_directive("ssl_stapling"),
        lambda c: _directive_on("ssl_stapling")(c) or "ssl_ocsp" in c.get("directives", {}))),
    (re.compile(r"\bssi\b", re.I), Feature(
        "ssi", {"fr": "SSI", "en": "SSI"}, _remove_directive("ssi"), _directive_on("ssi"))),
    (re.compile(r"\bdav\b|webdav", re.I), Feature(
        "dav", {"fr": "WebDAV", "en": "WebDAV"}, _remove_directive("dav_methods"), _directive("dav_methods"))),
    (re.compile(r"slice", re.I), Feature(
        "slice", {"fr": "module slice", "en": "slice module"}, _remove_directive("slice"), _directive("slice"))),
]
CORE = Feature("core", {"fr": "cœur de nginx", "en": "nginx core"}, None, None)


def classify(title: str) -> Feature:
    for pattern, feature in FEATURES:
        if pattern.search(title):
            return feature
    return CORE


def feature_used(feature: Feature, config: dict[str, Any] | None) -> bool:
    if feature.used is None or config is None:
        return True  # unknown configuration: assume exposed
    return feature.used(config)


# --------------------------------------------------------------------------
# Sources


class SourceError(Exception):
    pass


def http_get(url: str, accept: str = "application/json") -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise SourceError(f"{urllib.parse.urlsplit(url).netloc}: {error}") from error


@dataclass
class NginxAdvisory:
    title: str
    cve: str | None
    vulnerable: str
    not_vulnerable: str


def parse_nginx_advisories(page: str) -> list[NginxAdvisory]:
    advisories = []
    for item in re.findall(r"<li><p>(.*?)</p></li>", page, re.S):
        lines = [html.unescape(re.sub(r"<[^>]+>", "", part)).strip() for part in item.split("<br>")]
        lines = [line for line in lines if line]
        if not lines:
            continue
        fields = {}
        cve = None
        for line in lines[1:]:
            if ":" in line and line.split(":", 1)[0] in ("Not vulnerable", "Vulnerable", "Severity"):
                key, value = line.split(":", 1)
                fields[key] = value.strip()
            elif re.fullmatch(r"CVE-\d{4}-\d+", line):
                cve = line
        if "Vulnerable" in fields:
            advisories.append(NginxAdvisory(lines[0], cve, fields["Vulnerable"], fields.get("Not vulnerable", "")))
    if not advisories:
        raise SourceError("nginx.org: no advisory found in the page (format changed?)")
    return advisories


def fetch_nginx_advisories() -> list[NginxAdvisory]:
    return parse_nginx_advisories(http_get(NGINX_ADVISORIES_URL, "text/html").decode("utf-8", "replace"))


def fetch_cve_score(cve: str) -> float | None:
    record = json.loads(http_get(CVE_RECORD_URL.format(cve=cve)))
    containers = record.get("containers") or {}
    return best_cvss([containers.get("cna", {}).get("metrics"), [adp.get("metrics") for adp in containers.get("adp") or []]])


def fetch_github_advisories() -> list[dict[str, Any]]:
    data = json.loads(http_get(GITHUB_ADVISORIES_URL, "application/vnd.github+json"))
    if not isinstance(data, list):
        raise SourceError(f"api.github.com: unexpected answer {str(data)[:120]}")
    return data


def fetch_npm_cves() -> list[dict[str, Any]]:
    data = json.loads(http_get(NVD_NPM_URL))
    return [item.get("cve", {}) for item in data.get("vulnerabilities") or []]


class HomeAssistant:
    """Supervisor and Core APIs, reached with the App's Supervisor token."""

    def __init__(self, token: str | None) -> None:
        self.token = token

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        if not self.token:
            raise SourceError("SUPERVISOR_TOKEN is not available")
        request = urllib.request.Request(
            f"{SUPERVISOR_URL}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
                raw = response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise SourceError(f"supervisor {path}: {error}") from error
        return json.loads(raw) if raw else None

    def info(self, path: str) -> dict[str, Any]:
        answer = self._call("GET", path)
        return answer.get("data", {}) if isinstance(answer, dict) else {}

    def versions(self) -> dict[str, tuple[int, ...] | None]:
        versions: dict[str, tuple[int, ...] | None] = {}
        for component, path in (("core", "/core/info"), ("supervisor", "/supervisor/info"), ("os", "/os/info")):
            try:
                versions[component] = version_tuple(self.info(path).get("version"))
            except SourceError as error:
                log.debug("Cannot read the %s version: %s", component, error)
                versions[component] = None
        if versions["core"] is None:
            raise SourceError("supervisor: cannot read the Home Assistant Core version")
        return versions

    def npm_app(self, slug: str) -> dict[str, Any] | None:
        """State of the Nginx Proxy Manager app. The Supervisor only lets
        this app read ".../info" paths, not the list of installed apps: by
        default NPM is looked up in the same repository as this app, whose
        slugs share the repository prefix ("<prefix>_security_watch")."""
        slug = slug or npm_slug_beside(self.info("/addons/self/info").get("slug"))
        if not slug:
            return None
        return self.info(f"/addons/{slug}/info")

    def call_service(self, domain: str, service: str, data: dict[str, Any]) -> None:
        self._call("POST", f"/core/api/services/{domain}/{service}", data)


# --------------------------------------------------------------------------
# Messages

TEXT = {
    "fr": {
        "nginx_alert_title": "⚠️ Faille grave nginx : {feature}",
        "nginx_reminder_title": "⏰ Rappel : faille nginx non corrigée ({feature})",
        "nginx_body": "{title} ({id}, CVSS {score}).\nTon NPM est touché : nginx {version}, {feature} actif.\n"
                      "Parade : {mitigation}.\nCorrigé à partir de nginx {fixed}.",
        "no_mitigation": "pas de réglage à couper ; arrête NPM jusqu'au correctif (WireGuard reste disponible)",
        "mitigated_title": "✅ {feature} désactivé : plus exposé",
        "mitigated_body": "Tu n'es plus exposé à {id} ({title}). La faille n'est pas encore corrigée dans NPM : "
                          "tu seras prévenu quand ce sera le cas.",
        "stopped_title": "✅ NPM arrêté : plus exposé",
        "stopped_body": "NPM est arrêté : {id} ({title}) n'est plus joignable depuis Internet.",
        "resolved_title": "✅ Faille corrigée : {id}",
        "nginx_resolved_body": "NPM est passé à nginx {version} : {id} ({title}) est corrigée.",
        "reenable": " Tu peux réactiver {feature}.",
        "relaunch": " Tu peux relancer NPM.",
        "ha_alert_title": "⚠️ Faille {severity} dans {component}",
        "ha_reminder_title": "⏰ Rappel : faille {severity} dans {component}",
        "ha_body": "{summary} ({id}).\nTa version {version} est touchée. Corrigé en {fixed}.\nParade : mets à jour {component}.",
        "ha_no_fix": "{summary} ({id}).\nTa version {version} est touchée et aucun correctif n'est publié.\n"
                     "Parade : si la faille est exploitable à distance, arrête NPM jusqu'au correctif.",
        "ha_core_body": "{summary} ({id}).\nTa version {version} est touchée. Corrigé en {fixed}.\n"
                        "Parade : mets à jour Home Assistant tout de suite ; tant que ce n'est pas fait, "
                        "arrête NPM pour couper l'accès depuis Internet (WireGuard reste disponible).",
        "ha_core_no_fix": "{summary} ({id}).\nTa version {version} est touchée et aucun correctif n'est publié.\n"
                          "Parade : arrête NPM pour couper l'accès depuis Internet jusqu'au correctif "
                          "(WireGuard reste disponible).",
        "ha_resolved_body": "{component} est en {version} : {id} ({summary}) est corrigée.",
        "android_title": "⚠️ Faille {severity} dans l'app compagnon Android",
        "android_body": "{summary} ({id}).\nCorrigé en {fixed} : vérifie que l'app Home Assistant est à jour "
                        "sur ton téléphone (Play Store).",
        "npm_alert_title": "⚠️ Faille grave dans Nginx Proxy Manager",
        "npm_reminder_title": "⏰ Rappel : faille Nginx Proxy Manager",
        "npm_body": "{summary} ({id}, CVSS {score}).\nTa version {version} est touchée.\n"
                    "Parade : mets NPM à jour dès qu'une version corrigée est disponible ; en attendant, "
                    "si la faille est exploitable sans connexion, arrête NPM.",
        "npm_unknown_body": "{summary} ({id}, CVSS {score}).\nImpossible de savoir si ta version {version} est "
                            "touchée : vérifie l'avis.",
        "npm_resolved_body": "NPM est en {version} : {id} est corrigée.",
        "unknown_title": "⚠️ Faille grave à vérifier : {component}",
        "unknown_body": "{summary} ({id}).\nLes versions touchées ne sont pas lisibles : vérifie si ta version "
                        "{version} est concernée.",
        "source_down_title": "⚠️ Veille sécurité : source muette",
        "source_down_body": "{source} ne répond plus depuis {minutes} min ({error}). "
                            "Ce qu'elle publie n'est plus surveillé.",
        "source_up_title": "✅ Veille sécurité : source rétablie",
        "source_up_body": "{source} répond de nouveau.",
        "unknown_score": "non publié",
    },
    "en": {
        "nginx_alert_title": "⚠️ Serious nginx vulnerability: {feature}",
        "nginx_reminder_title": "⏰ Reminder: unfixed nginx vulnerability ({feature})",
        "nginx_body": "{title} ({id}, CVSS {score}).\nYour NPM is affected: nginx {version}, {feature} in use.\n"
                      "Workaround: {mitigation}.\nFixed in nginx {fixed}.",
        "no_mitigation": "no setting to turn off; stop NPM until the fix (WireGuard stays available)",
        "mitigated_title": "✅ {feature} turned off: no longer exposed",
        "mitigated_body": "You are no longer exposed to {id} ({title}). NPM does not ship the fix yet: "
                          "you will be told when it does.",
        "stopped_title": "✅ NPM stopped: no longer exposed",
        "stopped_body": "NPM is stopped: {id} ({title}) can no longer be reached from the Internet.",
        "resolved_title": "✅ Vulnerability fixed: {id}",
        "nginx_resolved_body": "NPM now runs nginx {version}: {id} ({title}) is fixed.",
        "reenable": " You can turn {feature} back on.",
        "relaunch": " You can start NPM again.",
        "ha_alert_title": "⚠️ {severity} vulnerability in {component}",
        "ha_reminder_title": "⏰ Reminder: {severity} vulnerability in {component}",
        "ha_body": "{summary} ({id}).\nYour version {version} is affected. Fixed in {fixed}.\nWorkaround: update {component}.",
        "ha_no_fix": "{summary} ({id}).\nYour version {version} is affected and no fix is published.\n"
                     "Workaround: if it can be exploited remotely, stop NPM until the fix.",
        "ha_core_body": "{summary} ({id}).\nYour version {version} is affected. Fixed in {fixed}.\n"
                        "Workaround: update Home Assistant now; until it is done, stop NPM to cut access "
                        "from the Internet (WireGuard stays available).",
        "ha_core_no_fix": "{summary} ({id}).\nYour version {version} is affected and no fix is published.\n"
                          "Workaround: stop NPM to cut access from the Internet until the fix "
                          "(WireGuard stays available).",
        "ha_resolved_body": "{component} is now {version}: {id} ({summary}) is fixed.",
        "android_title": "⚠️ {severity} vulnerability in the Android companion app",
        "android_body": "{summary} ({id}).\nFixed in {fixed}: check that the Home Assistant app is up to date "
                        "on your phone (Play Store).",
        "npm_alert_title": "⚠️ Serious Nginx Proxy Manager vulnerability",
        "npm_reminder_title": "⏰ Reminder: Nginx Proxy Manager vulnerability",
        "npm_body": "{summary} ({id}, CVSS {score}).\nYour version {version} is affected.\n"
                    "Workaround: update NPM as soon as a fixed version is available; meanwhile, if it can be "
                    "exploited without logging in, stop NPM.",
        "npm_unknown_body": "{summary} ({id}, CVSS {score}).\nCannot tell whether your version {version} is "
                            "affected: check the advisory.",
        "npm_resolved_body": "NPM is now {version}: {id} is fixed.",
        "unknown_title": "⚠️ Serious vulnerability to check: {component}",
        "unknown_body": "{summary} ({id}).\nThe affected versions cannot be read: check whether your version "
                        "{version} is concerned.",
        "source_down_title": "⚠️ Security Watch: source silent",
        "source_down_body": "{source} has not answered for {minutes} min ({error}). What it publishes is no "
                            "longer watched.",
        "source_up_title": "✅ Security Watch: source back",
        "source_up_body": "{source} answers again.",
        "unknown_score": "not published",
    },
}

SEVERITY_LABEL = {
    "fr": {"critical": "critique", "high": "haute", "medium": "moyenne", "low": "basse"},
    "en": {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"},
}
COMPONENT_LABEL = {
    "core": "Home Assistant Core",
    "supervisor": "Home Assistant Supervisor",
    "os": "Home Assistant OS",
}


def shorten(text: str, limit: int = 220) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


@dataclass
class Message:
    key: str
    title: str
    body: str
    urgent: bool = True


# --------------------------------------------------------------------------
# Options and state


@dataclass
class Options:
    notify_services: list[str] = field(default_factory=list)
    persistent_notification: bool = True
    language: str = "fr"
    check_interval_minutes: int = 60
    source_alert_minutes: int = 60
    reminder_hours: int = 24
    min_cvss: float = 7.0
    min_github_severity: str = "high"
    npm_app_slug: str = ""
    log_level: str = "info"

    @classmethod
    def load(cls, path: Path = OPTIONS_FILE) -> "Options":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        options = cls()
        for name in options.__dataclass_fields__:
            if name in raw and raw[name] is not None:
                setattr(options, name, raw[name])
        options.notify_services = [
            str(item).strip().removeprefix("notify.") for item in options.notify_services if str(item).strip()
        ]
        options.language = options.language if options.language in TEXT else "fr"
        return options


class State:
    def __init__(self, path: Path = STATE_FILE) -> None:
        self.path = path
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("advisories", {})
        self.data.setdefault("sources", {})
        self.data.setdefault("cvss", {})

    @property
    def advisories(self) -> dict[str, dict[str, Any]]:
        return self.data["advisories"]

    @property
    def sources(self) -> dict[str, dict[str, Any]]:
        return self.data["sources"]

    @property
    def cvss(self) -> dict[str, float | None]:
        return self.data["cvss"]

    def save(self) -> None:
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.data, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(temporary, self.path)


# --------------------------------------------------------------------------
# Evaluation


@dataclass
class Finding:
    """One advisory as it applies to this installation right now."""

    key: str
    kind: str  # nginx | ha | android | npm
    ident: str
    exposed: bool  # affected, serious and reachable now
    affected: bool | None  # version affected (None: unknown)
    mitigated_by: str | None = None  # "feature" | "stopped" when affected but not reachable
    params: dict[str, Any] = field(default_factory=dict)


class Watcher:
    def __init__(self, options: Options, state: State, ha: HomeAssistant,
                 fetchers: dict[str, Callable[[], Any]] | None = None,
                 clock: Callable[[], dt.datetime] = now,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.options = options
        self.state = state
        self.ha = ha
        self.clock = clock
        self.sleep = sleep
        self.fetchers = fetchers or {
            "nginx.org": fetch_nginx_advisories,
            "api.github.com": fetch_github_advisories,
            "services.nvd.nist.gov": fetch_npm_cves,
            "supervisor": ha.versions,
        }
        self.text = TEXT[options.language]
        self.outbox: list[Message] = []
        self.npm_stopped = False  # installed and deliberately not running

    # ---- sources

    def fetch(self, name: str) -> Any:
        """Fetch one source with retries; record its health. None on failure."""
        error: Exception | None = None
        for attempt, delay in enumerate((0, *RETRY_DELAYS)):
            if delay:
                log.warning("%s failed (%s); retrying in %d s", name, error, delay)
                self.sleep(delay)
            try:
                result = self.fetchers[name]()
                self.source_ok(name)
                return result
            except (SourceError, ValueError, KeyError) as exc:
                error = exc
        self.source_failed(name, str(error))
        return None

    def source_ok(self, name: str) -> None:
        record = self.state.sources.setdefault(name, {})
        if record.get("alerted"):
            self.queue(f"source:{name}", self.text["source_up_title"],
                       self.text["source_up_body"].format(source=name), urgent=False)
            log.info("Source %s answers again", name)
        record.update(last_success=self.clock().isoformat(), failing_since=None, alerted=False, error=None)

    def source_failed(self, name: str, error: str) -> None:
        record = self.state.sources.setdefault(name, {})
        current = self.clock()
        record.setdefault("failing_since", None)
        if not record["failing_since"]:
            record["failing_since"] = current.isoformat()
        record["error"] = shorten(error, 160)
        reference = parse_time(record.get("last_success")) or parse_time(record["failing_since"]) or current
        minutes = int((current - reference).total_seconds() // 60)
        log.error("Source %s failed: %s (silent for %d min)", name, error, minutes)
        if not record.get("alerted") and minutes >= self.options.source_alert_minutes:
            self.queue(f"source:{name}", self.text["source_down_title"],
                       self.text["source_down_body"].format(source=name, minutes=minutes, error=record["error"]))
            record["alerted"] = True

    # ---- notifications

    def queue(self, key: str, title: str, body: str, urgent: bool = True) -> None:
        self.outbox.append(Message(key, title, body, urgent))

    def deliver(self) -> set[str]:
        """Send the queued messages; return the keys nothing could be sent for."""
        failed: set[str] = set()
        for message in self.outbox:
            log.info("Notify: %s | %s", message.title, message.body.replace("\n", " "))
            sent = 0
            for service in self.options.notify_services:
                data: dict[str, Any] = {"title": message.title, "message": message.body}
                if service.startswith("mobile_app_"):
                    data["data"] = {"priority": "high", "ttl": 0, "channel": PRODUCT, "tag": message.key}
                try:
                    self.ha.call_service("notify", service, data)
                    sent += 1
                except SourceError as error:
                    log.error("notify.%s failed: %s", service, error)
            if self.options.persistent_notification:
                try:
                    self.ha.call_service("persistent_notification", "create", {
                        "title": message.title, "message": message.body,
                        "notification_id": "security_watch_" + re.sub(r"[^a-z0-9]+", "_", message.key.lower()),
                    })
                    sent += 1
                except SourceError as error:
                    log.error("persistent_notification failed: %s", error)
            if not sent:
                failed.add(message.key)
        self.outbox.clear()
        return failed

    # ---- findings

    def nginx_findings(self, advisories: list[NginxAdvisory], npm: dict[str, Any] | None,
                       npm_running: bool) -> list[Finding]:
        findings = []
        version = version_tuple((npm or {}).get("nginx_version"))
        if version is None:
            return findings
        config = (npm or {}).get("config")
        for advisory in advisories:
            ident = advisory.cve or advisory.title
            key = f"nginx:{ident}"
            affected = nginx_affected(version, advisory.vulnerable, advisory.not_vulnerable)
            if affected is None:
                affected = True  # unreadable range: assume affected, the score decides
            feature = classify(advisory.title)
            params = {"title": advisory.title, "id": ident, "version": version_text(version),
                      "fixed": nginx_fixed_in(advisory.not_vulnerable), "feature_key": feature.key,
                      "feature": feature.label[self.options.language],
                      "mitigation": (feature.mitigation or {}).get(self.options.language)
                      or self.text["no_mitigation"]}
            if not affected:
                findings.append(Finding(key, "nginx", ident, False, False, params=params))
                continue
            score = self.cvss(advisory.cve)
            params["score"] = f"{score:.1f}" if score is not None else self.text["unknown_score"]
            baseline = key in self.state.data.get("baseline", [])
            if score is None and baseline:
                # Old advisories without a published score (nginx.org lists
                # some it never fixed, such as CVE-2009-4487) were already
                # there at the first check: only new ones count as serious.
                params["why"] = "no CVSS, older than the first check"
                findings.append(Finding(key, "nginx", ident, False, True, mitigated_by="minor", params=params))
                continue
            if score is not None and score < self.options.min_cvss:
                params["why"] = f"CVSS {score:.1f} < {self.options.min_cvss:.1f}"
                findings.append(Finding(key, "nginx", ident, False, True, mitigated_by="minor", params=params))
                continue
            used = feature_used(feature, config)
            if used and npm_running:
                findings.append(Finding(key, "nginx", ident, True, True, params=params))
            else:
                findings.append(Finding(key, "nginx", ident, False, True,
                                        mitigated_by="feature" if not used else "stopped", params=params))
        return findings

    def cvss(self, cve: str | None) -> float | None:
        if not cve:
            return None
        if cve in self.state.cvss and self.state.cvss[cve] is not None:
            return self.state.cvss[cve]
        try:
            score = fetch_cve_score(cve)
        except (SourceError, ValueError) as error:
            log.warning("Cannot read the CVSS of %s: %s (treated as serious)", cve, error)
            return None
        self.state.cvss[cve] = score
        return score

    def github_findings(self, advisories: list[dict[str, Any]],
                        versions: dict[str, tuple[int, ...] | None]) -> list[Finding]:
        findings = []
        threshold = SEVERITY_RANK.get(self.options.min_github_severity, 3)
        for advisory in advisories:
            severity = str(advisory.get("severity") or "").lower()
            ident = advisory.get("ghsa_id") or advisory.get("cve_id") or "?"
            summary = shorten(advisory.get("summary") or "")
            published = parse_time(advisory.get("published_at"))
            for vulnerability in advisory.get("vulnerabilities") or []:
                component = component_of(vulnerability, advisory)
                if component is None:
                    continue
                key = f"github:{ident}:{component}"
                label = "Android" if component == "android" else COMPONENT_LABEL[component]
                params = {"id": ident, "summary": summary, "title": summary, "component": label,
                          "severity": SEVERITY_LABEL[self.options.language].get(severity, severity),
                          "fixed": shorten(vulnerability.get("patched_versions") or "?", 40)}
                serious = SEVERITY_RANK.get(severity, 3) >= threshold
                if component == "android":
                    recent = published is not None and self.clock() - published <= RECENT_ADVISORY
                    findings.append(Finding(key, "android", ident, serious and recent, None, params=params))
                    continue
                version = versions.get(component)
                if version is None:
                    continue
                params["version"] = version_text(version)
                affected = github_affected(version, vulnerability.get("vulnerable_version_range"),
                                           vulnerability.get("patched_versions"))
                if affected is None:
                    recent = published is not None and self.clock() - published <= RECENT_ADVISORY
                    findings.append(Finding(key, "unknown", ident, serious and recent, None, params=params))
                    continue
                if affected and not serious:
                    params["why"] = f"severity {severity or '?'} below {self.options.min_github_severity}"
                if affected and serious and component == "core" and self.npm_stopped:
                    # Home Assistant is reached from the Internet through NPM:
                    # a stopped NPM is the workaround until the update.
                    findings.append(Finding(key, "ha", ident, False, True, mitigated_by="stopped", params=params))
                    continue
                findings.append(Finding(key, "ha", ident, bool(affected and serious), affected, params=params))
        return findings

    def npm_findings(self, cves: list[dict[str, Any]], npm: dict[str, Any] | None,
                     npm_running: bool) -> list[Finding]:
        findings = []
        version = version_tuple((npm or {}).get("npm_version"))
        if version is None:
            return findings
        for cve in cves:
            text = description(cve)
            if not is_npm_cve(cve):
                continue
            ident = cve.get("id", "?")
            key = f"npm:{ident}"
            score = best_cvss(cve.get("metrics"))
            params = {"id": ident, "summary": shorten(text), "version": version_text(version),
                      "component": "Nginx Proxy Manager",
                      "score": f"{score:.1f}" if score is not None else self.text["unknown_score"]}
            serious = score is None or score >= self.options.min_cvss
            affected = npm_affected_from_cve(version, cve)
            if affected is None:
                published = parse_time(cve.get("published"))
                recent = published is not None and self.clock() - published <= RECENT_ADVISORY
                findings.append(Finding(key, "npm_unknown", ident, serious and recent and npm_running, None,
                                        params=params))
                continue
            findings.append(Finding(key, "npm", ident, bool(affected and serious and npm_running), affected,
                                    mitigated_by=None if npm_running else "stopped", params=params))
        return findings

    # ---- transitions

    def apply(self, finding: Finding) -> None:
        record = self.state.advisories.get(finding.key)
        current = self.clock()
        text = self.text
        p = finding.params

        if finding.kind in ("android", "unknown", "npm_unknown"):
            # One notice only: the installed version cannot be compared.
            if finding.exposed and not record:
                if finding.kind == "android":
                    title, body = text["android_title"], text["android_body"]
                elif finding.kind == "npm_unknown":
                    title, body = text["npm_alert_title"], text["npm_unknown_body"]
                else:
                    title, body = text["unknown_title"], text["unknown_body"]
                self.queue(finding.key, title.format(**p), body.format(**p))
                self.state.advisories[finding.key] = {"status": "notified", "since": current.isoformat()}
            elif not record:
                self.state.advisories[finding.key] = {"status": "ignored", "since": current.isoformat()}
            return

        status = (record or {}).get("status")
        if finding.exposed:
            last = parse_time((record or {}).get("last_alert"))
            if status != "exposed":
                self.queue(finding.key, *self.alert_text(finding, reminder=False))
            elif last and current - last >= dt.timedelta(hours=self.options.reminder_hours):
                self.queue(finding.key, *self.alert_text(finding, reminder=True))
            else:
                return
            self.state.advisories[finding.key] = {
                "status": "exposed", "since": (record or {}).get("since") if status == "exposed" else current.isoformat(),
                "last_alert": current.isoformat(), "feature": p.get("feature"),
            }
            return

        if finding.affected and finding.mitigated_by in ("feature", "stopped"):
            if status == "exposed":
                if finding.mitigated_by == "feature":
                    self.queue(finding.key, text["mitigated_title"].format(**p), text["mitigated_body"].format(**p),
                               urgent=False)
                else:
                    self.queue(finding.key, text["stopped_title"].format(**p), text["stopped_body"].format(**p),
                               urgent=False)
            new_status = "mitigated" if status in ("exposed", "mitigated") else "unused"
            self.state.advisories[finding.key] = {"status": new_status, "since": current.isoformat(),
                                                  "feature": p.get("feature"),
                                                  "mitigated_by": finding.mitigated_by}
            return

        if finding.affected is False and status in ("exposed", "mitigated"):
            body_key = {"nginx": "nginx_resolved_body", "ha": "ha_resolved_body", "npm": "npm_resolved_body"}[finding.kind]
            body = text[body_key].format(**p)
            if status == "mitigated" and (record or {}).get("mitigated_by") == "feature":
                body += text["reenable"].format(feature=(record or {}).get("feature") or p.get("feature"))
            elif status == "mitigated" and (record or {}).get("mitigated_by") == "stopped":
                body += text["relaunch"]
            self.queue(finding.key, text["resolved_title"].format(**p), body, urgent=False)
        new_status = "resolved" if finding.affected is False else "minor"
        if not record or record.get("status") != new_status:
            if new_status == "minor":
                log.info("%s affects version %s but is not serious (%s): no alert",
                         finding.ident, p.get("version", "?"), p.get("why", "below thresholds"))
            self.state.advisories[finding.key] = {"status": new_status, "since": current.isoformat()}

    def alert_text(self, finding: Finding, reminder: bool) -> tuple[str, str]:
        text, p = self.text, finding.params
        if finding.kind == "nginx":
            title = text["nginx_reminder_title" if reminder else "nginx_alert_title"]
            return title.format(**p), text["nginx_body"].format(**p)
        if finding.kind == "npm":
            title = text["npm_reminder_title" if reminder else "npm_alert_title"]
            return title.format(**p), text["npm_body"].format(**p)
        title = text["ha_reminder_title" if reminder else "ha_alert_title"]
        no_fix = p.get("fixed", "?") in ("?", "N/A", "n/a") or version_tuple(p.get("fixed")) is None
        prefix = "ha_core" if finding.key.endswith(":core") else "ha"
        body = text[f"{prefix}_no_fix" if no_fix else f"{prefix}_body"]
        return title.format(**p), body.format(**p)

    # ---- NPM facts

    def npm_facts(self) -> tuple[dict[str, Any] | None, bool]:
        """NPM facts and whether NPM runs. Missing facts while it runs are a
        silent source."""
        try:
            app = self.ha.npm_app(self.options.npm_app_slug)
        except SourceError as error:
            log.warning("Cannot read the NPM app state: %s (assuming it runs)", error)
            app = {"state": "started"}
        self.npm_stopped = False
        if not app:
            log.info("Nginx Proxy Manager is not installed: nginx and NPM advisories are skipped")
            return None, False
        running = app.get("state") == "started"
        self.npm_stopped = not running
        if not running:
            log.info("Nginx Proxy Manager is %s: it exposes nothing", app.get("state"))
        try:
            info = json.loads(NPM_INFO_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            if running:
                self.source_failed("npm_info.json", f"{NPM_INFO_FILE}: {error}")
            return None, running
        generated = parse_time(info.get("generated_at"))
        if running and (generated is None or self.clock() - generated > NPM_INFO_MAX_AGE):
            self.source_failed("npm_info.json", f"not refreshed since {info.get('generated_at')}")
        elif running:
            self.source_ok("npm_info.json")
        if info.get("config_error"):
            log.warning("NPM could not read its nginx configuration (%s): every feature counts as used",
                        info["config_error"])
        return info, running

    # ---- one check

    def check(self) -> None:
        started = self.clock()
        npm, npm_running = self.npm_facts()
        versions = self.fetch("supervisor") or {}
        findings: list[Finding] = []
        nginx = self.fetch("nginx.org") if npm else None
        if nginx is not None:
            if "baseline" not in self.state.data:
                self.state.data["baseline"] = [f"nginx:{item.cve or item.title}" for item in nginx]
            findings += self.nginx_findings(nginx, npm, npm_running)
        github = self.fetch("api.github.com")
        if github is not None:
            findings += self.github_findings(github, versions)
        nvd = self.fetch("services.nvd.nist.gov") if npm else None
        if nvd is not None:
            findings += self.npm_findings(nvd, npm, npm_running)
        before = json.loads(json.dumps(self.state.advisories))
        for finding in findings:
            self.apply(finding)
        exposed = [finding.ident for finding in findings if finding.exposed and finding.kind in ("nginx", "ha", "npm")]
        for key in self.deliver():
            # Nothing could be sent: restore the previous state so the next
            # check sends the message again.
            if key.startswith("source:"):
                self.state.sources.get(key.removeprefix("source:"), {})["alerted"] = False
            elif key in before:
                self.state.advisories[key] = before[key]
            else:
                self.state.advisories.pop(key, None)
        self.state.data["last_check"] = started.isoformat()
        self.state.save()
        log.info(
            "Check done in %ds: NPM %s (nginx %s, %s), Core %s, Supervisor %s, OS %s; %d advisories read; exposed: %s",
            int((self.clock() - started).total_seconds()),
            (npm or {}).get("npm_version", "?"), (npm or {}).get("nginx_version", "?"),
            "running" if npm_running else "not running",
            version_text(versions.get("core")), version_text(versions.get("supervisor")),
            version_text(versions.get("os")), len(findings), ", ".join(exposed) or "none",
        )


def npm_slug_beside(own_slug: Any) -> str:
    """'deb013c7_security_watch' -> 'deb013c7_nginx_proxy_manager'."""
    own = str(own_slug or "")
    if not own.endswith("security_watch"):
        return ""
    return own[: -len("security_watch")] + "nginx_proxy_manager"


def component_of(vulnerability: dict[str, Any], advisory: dict[str, Any]) -> str | None:
    package = vulnerability.get("package") or {}
    name = str(package.get("name") or "").lower()
    ecosystem = str(package.get("ecosystem") or "").lower()
    summary = str(advisory.get("summary") or "")
    if "companion" in name or ecosystem in ("android", "ios"):
        if ecosystem == "ios" or "ios" in name:
            return None
        if ecosystem == "android" or "android" in name or "android" in summary.lower():
            return "android"
        return None if "ios" in summary.lower() else "android"
    if "supervisor" in name:
        return "supervisor"
    if "operating system" in name or name in ("home assistant os", "haos"):
        return "os"
    if name in ("home assistant core", "home assistant", "homeassistant") or ecosystem == "home assistant core":
        return "core"
    return None


def main() -> None:
    options = Options.load()
    setup_logging(options.log_level)
    log.info("Starting %s %s: check every %d min, source alert after %d min, reminder every %d h, "
             "CVSS >= %.1f, GitHub severity >= %s, notify: %s%s",
             PRODUCT, APP_VERSION, options.check_interval_minutes, options.source_alert_minutes,
             options.reminder_hours, options.min_cvss, options.min_github_severity,
             ", ".join(f"notify.{service}" for service in options.notify_services) or "none",
             " + persistent notification" if options.persistent_notification else "")
    if not options.notify_services and not options.persistent_notification:
        log.warning("No notification channel is configured: alerts only reach this log")
    watcher = Watcher(options, State(), HomeAssistant(os.environ.get("SUPERVISOR_TOKEN")))
    interval = max(15, int(options.check_interval_minutes)) * 60
    while True:
        started = time.monotonic()
        try:
            watcher.check()
        except Exception:  # keep watching whatever happened in one check
            log.exception("Check failed")
        time.sleep(max(60, interval - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
