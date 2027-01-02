#!/usr/bin/env python3
"""Home Assistant app that autoblocks UniFi IDS/IPS attacker IPs."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import http.client
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import ssl
import stat
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


OPTIONS_PATH = "/data/options.json"
STATE_PATH = "/data/state.json"
HISTORY_PATH = "/data/history.json"
LAST_BACKUP_PATH = "/data/last_traffic_matching_list_backup.json"
ENCRYPTED_API_KEY_PATH = "/data/unifi_api_key.enc"
API_KEY_KEY_PATH = "/data/unifi_api_key.key"
LIST_TYPE = "IPV4_ADDRESSES"
ITEM_TYPE = "IP_ADDRESS"
MANAGED_VERSION = 1
PERMANENT_BAN_TTL_DAYS = 0
WEBHOOK_PORT = 37989
INGRESS_PORT = 8099
HISTORY_LIMIT = 1000
HA_EVENT_TYPE = "unifi_autoblock_ip_banned"


LOGGER = logging.getLogger("unifi_autoblock")
UPDATE_LOCK = threading.Lock()
HISTORY_LOCK = threading.Lock()


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def isoformat(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()


def parse_iso(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def load_json_file(path: str, default: Any) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as err:
        raise RuntimeError(f"Invalid JSON in {path}: {err}") from err


def save_json_file(path: str, data: Any) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp_path, path)


def save_private_json_file(path: str, data: Any) -> None:
    payload = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    save_private_bytes(path, payload)


def load_history() -> list[dict[str, Any]]:
    history = load_json_file(HISTORY_PATH, [])
    if not isinstance(history, list):
        raise RuntimeError(f"Invalid history in {HISTORY_PATH}: expected a JSON array")
    return [entry for entry in history if isinstance(entry, dict)]


def append_history(action: str, ip: str, details: dict[str, Any] | None = None) -> None:
    entry: dict[str, Any] = {
        "timestamp": isoformat(utc_now()),
        "action": action,
        "ip": ip,
    }
    if details:
        for key in (
            "severity",
            "signature",
            "region",
            "destination",
            "destination_port",
            "protocol",
        ):
            value = details.get(key)
            if value is not None and value != "":
                entry[key] = value
    with HISTORY_LOCK:
        history = load_history()
        history.append(entry)
        save_json_file(HISTORY_PATH, history[-HISTORY_LIMIT:])


def record_expired_history(expired: list[str]) -> None:
    for ip in expired:
        append_history("expired", ip)


def save_private_bytes(path: str, data: bytes) -> None:
    tmp_path = f"{path}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    with os.fdopen(os.open(tmp_path, flags, 0o600), "wb") as handle:
        handle.write(data)
    os.replace(tmp_path, path)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def redact(value: str | None) -> str:
    if not value:
        return "<empty>"
    return "<redacted>"


def load_or_create_api_key_encryption_key() -> bytes:
    try:
        with open(API_KEY_KEY_PATH, "rb") as handle:
            key = handle.read().strip()
    except FileNotFoundError:
        key = Fernet.generate_key()
        save_private_bytes(API_KEY_KEY_PATH, key + b"\n")
        LOGGER.info("Generated local UniFi API key encryption key")
    try:
        Fernet(key)
    except ValueError as err:
        raise RuntimeError(f"Invalid UniFi API key encryption key in {API_KEY_KEY_PATH}") from err
    return key


def encrypt_unifi_api_key(api_key: str) -> None:
    key = load_or_create_api_key_encryption_key()
    encrypted = Fernet(key).encrypt(api_key.encode("utf-8"))
    payload = {
        "version": 1,
        "algorithm": "fernet",
        "token": encrypted.decode("ascii"),
    }
    save_private_json_file(ENCRYPTED_API_KEY_PATH, payload)
    LOGGER.info("Encrypted UniFi API key in local app data")


def decrypt_unifi_api_key() -> str:
    payload = load_json_file(ENCRYPTED_API_KEY_PATH, {})
    if not payload:
        raise RuntimeError("Missing UniFi API key. Enter the UniFi API key in the app configuration.")
    if payload.get("algorithm") != "fernet" or not payload.get("token"):
        raise RuntimeError(f"Invalid encrypted UniFi API key file: {ENCRYPTED_API_KEY_PATH}")

    try:
        with open(API_KEY_KEY_PATH, "rb") as handle:
            key = handle.read().strip()
    except FileNotFoundError as err:
        raise RuntimeError(
            "The encrypted UniFi API key cannot be decrypted because the local encryption key is missing. "
            "Enter the UniFi API key again in the app configuration."
        ) from err

    try:
        decrypted = Fernet(key).decrypt(str(payload["token"]).encode("ascii"))
    except (InvalidToken, ValueError) as err:
        raise RuntimeError(
            "The encrypted UniFi API key could not be decrypted. "
            "Enter the UniFi API key again in the app configuration."
        ) from err
    return decrypted.decode("utf-8")


def parse_destination_ports(values: Any) -> set[int]:
    if not isinstance(values, list) or not values:
        raise RuntimeError("allowed_destination_ports must contain at least one port")
    try:
        ports = set(int(value) for value in values)
    except (TypeError, ValueError) as err:
        raise RuntimeError(
            "allowed_destination_ports must contain only integer port numbers"
        ) from err
    invalid_ports = sorted(port for port in ports if not 1 <= port <= 65535)
    if invalid_ports:
        raise RuntimeError(
            "allowed_destination_ports contains invalid ports: "
            + ", ".join(str(port) for port in invalid_ports)
        )
    return ports


def normalize_certificate_sha256(value: Any) -> str:
    fingerprint = str(value or "").strip()
    fingerprint = re.sub(r"^sha256\s+fingerprint\s*=\s*", "", fingerprint, flags=re.I)
    fingerprint = fingerprint.replace(":", "").replace(" ", "").lower()
    if fingerprint and not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise RuntimeError("unifi_certificate_sha256 must contain exactly 64 hexadecimal characters")
    return fingerprint


def sanitize_unifi_error(value: str, api_key: str) -> str:
    return value.replace(api_key, "<redacted>") if api_key else value


def save_supervisor_options(options: dict[str, Any], action: str) -> None:
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        raise RuntimeError(f"SUPERVISOR_TOKEN is unavailable; cannot {action}")

    payload = json.dumps({"options": options}).encode("utf-8")
    request = urllib.request.Request(
        "http://supervisor/addons/self/options",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Could not {action}: HTTP {err.code}: {body}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"Could not {action}: {err}") from err


def clear_supervisor_unifi_api_key_value(raw_options: dict[str, Any]) -> None:
    sanitized = dict(raw_options)
    sanitized["unifi_api_key"] = ""
    sanitized["allowed_destination_ports"] = [
        str(port)
        for port in sorted(
            parse_destination_ports(raw_options.get("allowed_destination_ports", ["443"]))
        )
    ]
    save_supervisor_options(sanitized, "clear the UniFi API key value")
    LOGGER.info("Cleared UniFi API key value from app configuration")


def resolve_unifi_api_key(raw_options: dict[str, Any]) -> str:
    configured = str(raw_options.get("unifi_api_key") or "").strip()
    if configured:
        if os.environ.get("UNIFI_AUTOBLOCK_SECRETS_PREPARED") == "1":
            return decrypt_unifi_api_key()
        encrypt_unifi_api_key(configured)
        clear_supervisor_unifi_api_key_value(raw_options)
        raw_options["unifi_api_key"] = ""
        return configured
    return decrypt_unifi_api_key()


def prepare_secrets() -> None:
    raw_options = load_json_file(OPTIONS_PATH, {})
    configure_logging(str(raw_options.get("log_level", "info")).upper())
    normalized_ports = [
        str(port)
        for port in sorted(
            parse_destination_ports(raw_options.get("allowed_destination_ports", ["443"]))
        )
    ]
    configured = str(raw_options.get("unifi_api_key") or "").strip()
    ports_need_update = raw_options.get("allowed_destination_ports") != normalized_ports
    if not configured and not ports_need_update:
        return
    updated_options = dict(raw_options)
    updated_options["allowed_destination_ports"] = normalized_ports
    if configured:
        encrypt_unifi_api_key(configured)
        updated_options["unifi_api_key"] = ""
    save_supervisor_options(updated_options, "normalize app configuration")
    if configured:
        LOGGER.info("Cleared UniFi API key value from app configuration")
    if ports_need_update:
        LOGGER.info("Normalized protected destination ports for the visual configuration editor")


def resolve_controller_source_networks(unifi_base_url: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    parsed = urllib.parse.urlparse(unifi_base_url)
    host = parsed.hostname
    if not host:
        raise RuntimeError("unifi_base_url must include a hostname or IP address")

    try:
        address = ipaddress.ip_address(host)
        return [ipaddress.ip_network(address)]
    except ValueError:
        pass

    networks = []
    try:
        for family, _, _, _, sockaddr in socket.getaddrinfo(host, None):
            if family not in (socket.AF_INET, socket.AF_INET6):
                continue
            address = ipaddress.ip_address(sockaddr[0])
            network = ipaddress.ip_network(address)
            if network not in networks:
                networks.append(network)
    except socket.gaierror as err:
        raise RuntimeError(f"Could not resolve UniFi controller host {host!r}: {err}") from err

    if not networks:
        raise RuntimeError(f"Could not resolve UniFi controller host {host!r}")
    return networks


class Config:
    def __init__(self, raw: dict[str, Any], unifi_api_key: str) -> None:
        self.unifi_base_url = str(raw["unifi_base_url"]).rstrip("/")
        if not self.unifi_base_url.startswith("https://"):
            raise RuntimeError("unifi_base_url must use https://. Plain HTTP would expose the UniFi API key.")
        self.unifi_site_id = str(raw.get("unifi_site_id") or "").strip()
        self.traffic_matching_list_id = str(raw.get("traffic_matching_list_id") or "").strip()
        self.traffic_matching_list_name = str(raw.get("traffic_matching_list_name") or "").strip()
        self.unifi_api_key = unifi_api_key
        self.webhook_token = ""
        self.webhook_auth_token = ""
        self.verify_ssl = bool(raw.get("verify_ssl", False))
        self.unifi_certificate_sha256 = normalize_certificate_sha256(
            raw.get("unifi_certificate_sha256")
        )
        if not self.verify_ssl and not self.unifi_certificate_sha256:
            raise RuntimeError(
                "Secure UniFi TLS refused: enable verify_ssl or configure "
                "unifi_certificate_sha256 before the API key can be sent"
            )
        self.dry_run = bool(raw.get("dry_run", True))
        self.allowed_destinations = set(str(v) for v in raw.get("allowed_destinations", []))
        self.allowed_destination_ports = parse_destination_ports(
            raw.get("allowed_destination_ports", ["443"])
        )
        self.min_severity = int(raw.get("min_severity", 0))
        self.ban_ttl_days = int(raw.get("ban_ttl_days", 30))
        self.webhook_source_networks = resolve_controller_source_networks(self.unifi_base_url)
        self.allowlist_cidrs = [
            ipaddress.ip_network(str(v), strict=False)
            for v in raw.get("allowlist_cidrs", [])
            if str(v).strip()
        ]
        self.log_level = str(raw.get("log_level", "info")).upper()

    @classmethod
    def load(cls) -> "Config":
        raw = load_json_file(OPTIONS_PATH, {})
        required = [
            "unifi_base_url",
        ]
        missing = [key for key in required if not raw.get(key)]
        if missing:
            raise RuntimeError(f"Missing required options: {', '.join(missing)}")
        unifi_api_key = resolve_unifi_api_key(raw)
        return cls(raw, unifi_api_key)

    def integration_url(self, path: str) -> str:
        return f"{self.unifi_base_url}/proxy/network/integration/v1{path}"

    @property
    def traffic_list_url(self) -> str:
        if not self.unifi_site_id or not self.traffic_matching_list_id:
            raise RuntimeError("UniFi site and traffic matching list must be resolved before use")
        return self.integration_url(
            f"/sites/{self.unifi_site_id}/traffic-matching-lists/{self.traffic_matching_list_id}"
        )


def extract_collection(response: Any, label: str) -> list[dict[str, Any]]:
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        return [item for item in response["data"] if isinstance(item, dict)]
    if isinstance(response, list):
        return [item for item in response if isinstance(item, dict)]
    raise RuntimeError(f"Unexpected UniFi API response while listing {label}")


def describe_items(items: list[dict[str, Any]]) -> str:
    if not items:
        return "<none>"
    lines = []
    for item in items:
        name = item.get("name") or item.get("desc") or item.get("id") or "<unnamed>"
        item_id = item.get("id", "<no id>")
        item_type = item.get("type")
        suffix = f" type={item_type}" if item_type else ""
        lines.append(f"- {name}: {item_id}{suffix}")
    return "\n".join(lines)


def resolve_unifi_targets(config: Config, client: UniFiClient) -> None:
    if not config.unifi_site_id:
        sites = client.list_sites()
        if len(sites) == 1:
            config.unifi_site_id = str(sites[0].get("id", ""))
            if not config.unifi_site_id:
                raise RuntimeError("The only UniFi site returned by the API has no id")
            LOGGER.info("Auto-detected UniFi site: %s", config.unifi_site_id)
        elif not sites:
            raise RuntimeError("No UniFi sites returned by the API")
        else:
            raise RuntimeError(
                "Multiple UniFi sites found; set unifi_site_id explicitly:\n"
                + describe_items(sites)
            )
    else:
        LOGGER.info("Using configured UniFi site: %s", config.unifi_site_id)

    if not config.traffic_matching_list_id:
        lists = client.list_traffic_matching_lists()
        ipv4_lists = [item for item in lists if item.get("type") == LIST_TYPE]
        if config.traffic_matching_list_name:
            matches = [
                item for item in ipv4_lists
                if item.get("name") == config.traffic_matching_list_name
            ]
            error_hint = "set traffic_matching_list_id explicitly"
        else:
            matches = ipv4_lists
            error_hint = "set traffic_matching_list_name or traffic_matching_list_id explicitly"

        if len(matches) == 1:
            selected = matches[0]
            config.traffic_matching_list_id = str(selected.get("id", ""))
            config.traffic_matching_list_name = str(selected.get("name", ""))
            if not config.traffic_matching_list_id or not config.traffic_matching_list_name:
                raise RuntimeError("The matching UniFi traffic matching list has no id or name")
            LOGGER.info(
                "Auto-detected traffic matching list %r: %s",
                config.traffic_matching_list_name,
                config.traffic_matching_list_id,
            )
        elif not matches:
            raise RuntimeError(
                f"No IPV4_ADDRESSES traffic matching list named "
                f"{config.traffic_matching_list_name!r} found. Available IPv4 lists:\n"
                + describe_items(ipv4_lists)
            )
        else:
            raise RuntimeError(
                f"Multiple IPV4_ADDRESSES traffic matching lists found; {error_hint}:\n"
                + describe_items(matches)
            )
    else:
        LOGGER.info("Using configured traffic matching list: %s", config.traffic_matching_list_id)

    traffic_list = client.get_traffic_list()
    validate_traffic_list(traffic_list, config)


class UniFiClient:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.context = ssl.create_default_context() if config.verify_ssl else ssl._create_unverified_context()

    def request(self, method: str, url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None
        headers = {
            "Accept": "application/json",
            "X-API-KEY": self.config.unifi_api_key,
        }
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        parsed = urllib.parse.urlsplit(url)
        connection = http.client.HTTPSConnection(
            parsed.hostname, parsed.port or 443, timeout=15, context=self.context
        )
        try:
            connection.connect()
            if self.config.unifi_certificate_sha256:
                certificate = connection.sock.getpeercert(binary_form=True) if connection.sock else b""
                actual = hashlib.sha256(certificate).hexdigest()
                if not hmac.compare_digest(actual, self.config.unifi_certificate_sha256):
                    raise RuntimeError(
                        "Secure UniFi TLS refused: certificate SHA-256 fingerprint mismatch "
                        f"(expected {self.config.unifi_certificate_sha256.upper()}, got {actual.upper()})"
                    )
            target = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            connection.request(method, target, body=data, headers=headers)
            response = connection.getresponse()
            body = response.read().decode("utf-8", errors="replace")
            if response.status >= 400:
                safe_body = sanitize_unifi_error(body, self.config.unifi_api_key)
                raise RuntimeError(f"UniFi API {method} {url} failed: HTTP {response.status}: {safe_body}")
            return json.loads(body) if body else {}
        except ssl.SSLCertVerificationError as err:
            raise RuntimeError(
                "Secure UniFi TLS refused: the controller certificate is not trusted; "
                "configure its SHA-256 fingerprint or install a trusted certificate"
            ) from err
        except (OSError, http.client.HTTPException) as err:
            safe_error = sanitize_unifi_error(str(err), self.config.unifi_api_key)
            raise RuntimeError(f"UniFi API {method} {url} failed: {safe_error}") from err
        finally:
            connection.close()

    def list_sites(self) -> list[dict[str, Any]]:
        response = self.request("GET", self.config.integration_url("/sites?limit=200"))
        return extract_collection(response, "sites")

    def list_traffic_matching_lists(self) -> list[dict[str, Any]]:
        if not self.config.unifi_site_id:
            raise RuntimeError("UniFi site must be resolved before listing traffic matching lists")
        response = self.request(
            "GET",
            self.config.integration_url(
                f"/sites/{self.config.unifi_site_id}/traffic-matching-lists?limit=200"
            ),
        )
        return extract_collection(response, "traffic matching lists")

    def get_traffic_list(self) -> dict[str, Any]:
        return self.request("GET", self.config.traffic_list_url)

    def update_traffic_list(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("PUT", self.config.traffic_list_url, payload)


def ensure_webhook_secrets(config: Config) -> tuple[str, str]:
    state = load_state()
    if os.path.exists(STATE_PATH):
        os.chmod(STATE_PATH, stat.S_IRUSR | stat.S_IWUSR)
    path_token = str(state.get("webhook_token") or "").strip()
    auth_token = str(state.get("webhook_auth_token") or "").strip()
    changed = False
    if not path_token:
        path_token = secrets.token_urlsafe(32)
        state["webhook_token"] = path_token
        changed = True
        LOGGER.info("Generated a persistent webhook URL token")
    if not auth_token:
        auth_token = secrets.token_urlsafe(32)
        state["webhook_auth_token"] = auth_token
        changed = True
        LOGGER.info("Generated a persistent webhook Bearer token")
    if changed:
        save_private_json_file(STATE_PATH, state)
    config.webhook_token = path_token
    config.webhook_auth_token = auth_token
    return path_token, auth_token


def webhook_path(config: Config) -> str:
    if not config.webhook_token:
        raise RuntimeError("webhook token has not been initialized")
    return f"/webhook/{config.webhook_token}"


def webhook_display_port() -> int:
    raw_port = os.environ.get("WEBHOOK_DISPLAY_PORT", str(WEBHOOK_PORT))
    try:
        port = int(raw_port)
    except ValueError:
        return WEBHOOK_PORT
    if 1 <= port <= 65535:
        return port
    return WEBHOOK_PORT


def display_webhook_url(config: Config) -> str:
    return f"http://<HOME_ASSISTANT_IP>:{webhook_display_port()}{webhook_path(config)}"


def display_webhook_sources(config: Config) -> str:
    return ", ".join(str(network) for network in config.webhook_source_networks)


def load_state() -> dict[str, Any]:
    state = load_json_file(STATE_PATH, {})
    if not state:
        state = {
            "version": MANAGED_VERSION,
            "managed_ips": {},
        }
    state.setdefault("version", MANAGED_VERSION)
    state.setdefault("managed_ips", {})
    return state


def backup_traffic_list(data: dict[str, Any]) -> None:
    save_json_file(LAST_BACKUP_PATH, data)
    LOGGER.info("Saved UniFi traffic matching list backup before PUT: %s", LAST_BACKUP_PATH)


def fire_homeassistant_event(event_type: str, payload: dict[str, Any]) -> None:
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        LOGGER.warning("SUPERVISOR_TOKEN is unavailable; cannot fire Home Assistant event %s", event_type)
        return

    event_url = f"http://supervisor/core/api/events/{urllib.parse.quote(event_type)}"
    request = urllib.request.Request(
        event_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            response.read()
        LOGGER.info("Fired Home Assistant event %s", event_type)
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        LOGGER.warning("Could not fire Home Assistant event %s: HTTP %s: %s", event_type, err.code, body)
    except urllib.error.URLError as err:
        LOGGER.warning("Could not fire Home Assistant event %s: %s", event_type, err)


def is_allowed_source(remote_ip: str, config: Config) -> bool:
    try:
        parsed = ipaddress.ip_address(remote_ip)
    except ValueError:
        return False
    return any(parsed in network for network in config.webhook_source_networks)


def is_authorized_webhook(headers: Any, config: Config) -> bool:
    expected = f"Bearer {config.webhook_auth_token}"
    received = str(headers.get("Authorization") or "")
    return secrets.compare_digest(received, expected)


def public_ipv4(value: str) -> ipaddress.IPv4Address:
    parsed = ipaddress.ip_address(value)
    if not isinstance(parsed, ipaddress.IPv4Address):
        raise ValueError("source is not an IPv4 address")
    if not parsed.is_global:
        raise ValueError("source is not a public global IPv4 address")
    return parsed


def is_allowlisted(ip: ipaddress.IPv4Address, config: Config) -> bool:
    return any(ip in network for network in config.allowlist_cidrs)


def validate_event(event: dict[str, Any], config: Config) -> tuple[str, dict[str, Any]]:
    parameters = event.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("missing parameters object")

    checks = {
        "name": event.get("name") == "Threat Detected and Blocked",
        "act": parameters.get("act") == "blocked",
        "direction": parameters.get("UNIFIdirection") == "incoming",
        "policy_type": parameters.get("UNIFIpolicyType") == "IDS/IPS",
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError(f"event did not match required fields: {', '.join(failed)}")

    severity = int(event.get("severity", 0))
    if severity < config.min_severity:
        raise ValueError(f"severity {severity} is below configured minimum {config.min_severity}")

    dst = str(parameters.get("dst", ""))
    if config.allowed_destinations and dst not in config.allowed_destinations:
        raise ValueError(f"destination {dst} is not configured")

    try:
        dpt = int(parameters.get("dpt"))
    except (TypeError, ValueError) as err:
        raise ValueError("destination port is missing or invalid") from err
    if config.allowed_destination_ports and dpt not in config.allowed_destination_ports:
        raise ValueError(f"destination port {dpt} is not configured")

    source_ip = public_ipv4(str(parameters.get("src", "")))
    if is_allowlisted(source_ip, config):
        raise ValueError(f"source {source_ip} is allowlisted")

    details = {
        "severity": severity,
        "destination": dst,
        "destination_port": dpt,
        "protocol": parameters.get("proto"),
        "signature": parameters.get("UNIFIipsSignature"),
        "region": parameters.get("UNIFIsrcRegion"),
        "event_time": parameters.get("UNIFIutcTime"),
        "alarm_id": event.get("alarm_id"),
    }
    return str(source_ip), details


def validate_traffic_list(data: dict[str, Any], config: Config) -> list[dict[str, str]]:
    if data.get("type") != LIST_TYPE:
        raise RuntimeError(f"Traffic matching list type is {data.get('type')!r}, expected {LIST_TYPE}")
    if data.get("id") != config.traffic_matching_list_id:
        raise RuntimeError("Traffic matching list id mismatch")

    list_name = str(data.get("name") or "").strip()
    if config.traffic_matching_list_name and list_name != config.traffic_matching_list_name:
        raise RuntimeError(
            f"Traffic matching list name is {list_name!r}, "
            f"expected {config.traffic_matching_list_name!r}"
        )
    if not config.traffic_matching_list_name:
        if not list_name:
            raise RuntimeError("Traffic matching list name is missing")
        config.traffic_matching_list_name = list_name
    items = data.get("items")
    if not isinstance(items, list):
        raise RuntimeError("Traffic matching list items are missing")
    validated = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("type") != ITEM_TYPE:
            continue
        value = str(item.get("value", ""))
        try:
            public_ipv4(value)
        except ValueError:
            LOGGER.warning("Ignoring non-public IPv4 item already in UniFi list: %s", value)
            continue
        validated.append({"type": ITEM_TYPE, "value": value})
    return validated


def ban_expires_at(now: dt.datetime, ttl_days: int) -> str | None:
    """Return the expiration date of a ban, or None when bans are permanent."""
    if ttl_days == PERMANENT_BAN_TTL_DAYS:
        return None
    return isoformat(now + dt.timedelta(days=ttl_days))


def remove_expired_managed_items(
    items: list[dict[str, str]],
    state: dict[str, Any],
    now: dt.datetime,
    ttl_days: int,
    attacking_ip: str,
) -> tuple[list[dict[str, str]], list[str]]:
    if ttl_days == PERMANENT_BAN_TTL_DAYS:
        return items, []

    managed_ips = state.get("managed_ips", {})
    expired = []
    for ip, record in list(managed_ips.items()):
        # An IP that is attacking again gets its ban renewed, never expired.
        if ip == attacking_ip:
            continue
        try:
            if record["expires_at"] is None:
                continue
            expires_at = parse_iso(record["expires_at"])
        except (KeyError, ValueError, TypeError):
            expires_at = now
        if expires_at <= now:
            expired.append(ip)
            managed_ips.pop(ip, None)

    if not expired:
        return items, []

    expired_set = set(expired)
    filtered = [item for item in items if item["value"] not in expired_set]
    return filtered, expired


def process_event(event: dict[str, Any], config: Config, client: UniFiClient) -> dict[str, Any]:
    source_ip, details = validate_event(event, config)
    now = utc_now()

    with UPDATE_LOCK:
        state = load_state()

        if config.dry_run:
            LOGGER.info(
                "DRY RUN: would add %s to %s after IDS/IPS alert for %s:%s",
                source_ip,
                config.traffic_matching_list_name,
                details["destination"],
                details["destination_port"],
            )
            return {"status": "dry_run", "ip": source_ip, "details": details}

        traffic_list = client.get_traffic_list()
        items = validate_traffic_list(traffic_list, config)
        items, expired = remove_expired_managed_items(
            items, state, now, config.ban_ttl_days, source_ip
        )

        existing_ips = {item["value"] for item in items}
        if source_ip in existing_ips:
            if source_ip in state["managed_ips"]:
                record = state["managed_ips"][source_ip]
                record["last_seen"] = isoformat(now)
                record["hit_count"] = int(record.get("hit_count", 0)) + 1
                record["expires_at"] = ban_expires_at(now, config.ban_ttl_days)
                record["last_details"] = details

            if expired:
                payload = {
                    "type": LIST_TYPE,
                    "name": config.traffic_matching_list_name,
                    "items": items,
                }
                backup_traffic_list(traffic_list)
                client.update_traffic_list(payload)
                record_expired_history(expired)
            save_private_json_file(STATE_PATH, state)
            append_history("already_present", source_ip, details)
            LOGGER.info(
                "IP %s is already present in UniFi blocklist; IDS/IPS destination was %s:%s",
                source_ip,
                details["destination"],
                details["destination_port"],
            )
            return {"status": "already_present", "ip": source_ip, "expired_removed": expired}

        items.append({"type": ITEM_TYPE, "value": source_ip})
        payload = {
            "type": LIST_TYPE,
            "name": config.traffic_matching_list_name,
            "items": items,
        }
        backup_traffic_list(traffic_list)
        client.update_traffic_list(payload)
        verify = client.get_traffic_list()
        verified_items = validate_traffic_list(verify, config)
        verified_ips = {item["value"] for item in verified_items}
        if source_ip not in verified_ips:
            raise RuntimeError("UniFi update verification failed")
        if set(expired) & verified_ips:
            raise RuntimeError("UniFi expiration verification failed")

        record_expired_history(expired)

        expires_at = ban_expires_at(now, config.ban_ttl_days)
        state["managed_ips"][source_ip] = {
            "first_seen": isoformat(now),
            "last_seen": isoformat(now),
            "expires_at": expires_at,
            "hit_count": 1,
            "last_details": details,
        }
        save_private_json_file(STATE_PATH, state)
        append_history("blocked", source_ip, details)

    LOGGER.info(
        "Added %s to %s after IDS/IPS alert for %s:%s",
        source_ip,
        config.traffic_matching_list_name,
        details["destination"],
        details["destination_port"],
    )
    fire_homeassistant_event(
        HA_EVENT_TYPE,
        {
            "ip": source_ip,
            "list_name": config.traffic_matching_list_name,
            "list_id": config.traffic_matching_list_id,
            "site_id": config.unifi_site_id,
            "expires_at": expires_at,
            "ttl_days": config.ban_ttl_days,
            "destination": details.get("destination"),
            "destination_port": details.get("destination_port"),
            "severity": details.get("severity"),
            "protocol": details.get("protocol"),
            "signature": details.get("signature"),
            "region": details.get("region"),
            "event_time": details.get("event_time"),
            "alarm_id": details.get("alarm_id"),
            "expired_removed": expired,
        },
    )
    return {"status": "blocked", "ip": source_ip, "expired_removed": expired}


class Handler(BaseHTTPRequestHandler):
    server_version = "UniFiAutoblock/0.3"

    def log_message(self, fmt: str, *args: Any) -> None:
        LOGGER.debug("HTTP %s - %s", self.address_string(), fmt % args)

    def send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "dry_run": self.server.config.dry_run})
            return
        self.send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        config: Config = self.server.config
        expected_path = webhook_path(config)
        if self.path != expected_path:
            self.send_json(404, {"error": "not_found"})
            return

        remote_ip = self.client_address[0]
        if not is_allowed_source(remote_ip, config):
            LOGGER.warning("Rejected webhook from unauthorized source %s", remote_ip)
            self.send_json(403, {"error": "forbidden"})
            return

        if not is_authorized_webhook(self.headers, config):
            LOGGER.warning("Rejected webhook from %s with invalid Bearer authentication", remote_ip)
            self.send_json(401, {"error": "unauthorized"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(411, {"error": "invalid_content_length"})
            return
        if length <= 0 or length > 1024 * 1024:
            self.send_json(413, {"error": "invalid_body_size"})
            return

        raw_body = self.rfile.read(length)
        try:
            event = json.loads(raw_body.decode("utf-8"))
            if not isinstance(event, dict):
                raise ValueError("payload must be a JSON object")
            result = process_event(event, config, self.server.unifi_client)
            self.send_json(200, result)
        except ValueError as err:
            LOGGER.info("Ignored webhook event: %s", err)
            self.send_json(202, {"status": "ignored", "reason": str(err)})
        except Exception as err:
            LOGGER.exception("Failed to process webhook")
            self.send_json(500, {"error": "processing_failed", "reason": str(err)})


class AutoblockServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], config: Config, client: UniFiClient) -> None:
        super().__init__(address, Handler)
        self.config = config
        self.unifi_client = client


def start_ingress_server() -> ThreadingHTTPServer:
    from ingress_ui import IngressHandler

    server = ThreadingHTTPServer(("0.0.0.0", INGRESS_PORT), IngressHandler)
    server.history_loader = load_history
    thread = threading.Thread(target=server.serve_forever, name="ingress", daemon=True)
    thread.start()
    return server


def configure_logging(level: str) -> None:
    numeric = getattr(logging, level, logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main() -> None:
    raw_options = load_json_file(OPTIONS_PATH, {})
    configure_logging(str(raw_options.get("log_level", "info")).upper())
    config = Config.load()
    LOGGER.info("Starting UniFi Autoblock")
    LOGGER.info("UniFi base URL: %s", config.unifi_base_url)
    LOGGER.info("Traffic matching list name: %s", config.traffic_matching_list_name or "<auto-detect>")
    LOGGER.info("UniFi API key: %s", redact(config.unifi_api_key))
    if config.verify_ssl:
        LOGGER.info("UniFi TLS authentication: system certificate validation enabled")
    else:
        LOGGER.info("UniFi TLS authentication: pinned SHA-256 certificate fingerprint enabled")
    LOGGER.info("Dry run: %s", config.dry_run)
    ensure_webhook_secrets(config)
    LOGGER.info("============================================================")
    LOGGER.info("UniFi Alarm Manager webhook URL: %s", display_webhook_url(config))
    LOGGER.info("Replace <HOME_ASSISTANT_IP> with the local Home Assistant IP address")
    LOGGER.info("UniFi Alarm Manager authentication: Bearer %s", config.webhook_auth_token)
    LOGGER.info("Automatically accepted webhook source: %s", display_webhook_sources(config))
    LOGGER.info("============================================================")

    client = UniFiClient(config)
    resolve_unifi_targets(config, client)
    LOGGER.info("Resolved UniFi site ID: %s", config.unifi_site_id)
    LOGGER.info("Resolved traffic matching list ID: %s", config.traffic_matching_list_id)

    server = AutoblockServer(("0.0.0.0", WEBHOOK_PORT), config, client)
    ingress_server = start_ingress_server()
    LOGGER.info("Home Assistant Ingress listener started on port %s", INGRESS_PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Stopping UniFi Autoblock")
    finally:
        server.server_close()
        ingress_server.shutdown()
        ingress_server.server_close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--prepare-secrets":
        prepare_secrets()
        raise SystemExit(0)
    main()
