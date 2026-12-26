"""The options of the Configuration tab."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

HOST = re.compile(r"[A-Za-z0-9._-]+")


class SettingsError(ValueError):
    """Options the app cannot work with."""


@dataclass(frozen=True)
class Channel:
    """One RS485 channel of a converter."""

    host: str
    port: int
    bus: bool  # the line between the BMS, where nothing may be sent
    name: str = ""

    @property
    def url(self) -> str:
        return f"tcp://{self.host}:{self.port}"


@dataclass(frozen=True)
class Settings:
    read_only: bool = True
    channels: tuple[Channel, ...] = ()
    update_interval: int = 5
    entity_language: str = "en"
    log_level: str = "info"


def parse(options: dict) -> Settings:
    channels = []
    for item in options.get("channels") or []:
        host, port = str(item.get("host", "")).strip(), item.get("port")
        if not HOST.fullmatch(host) or not isinstance(port, int) or not 0 < port < 65536:
            raise SettingsError(f"invalid channel address: {host!r}, port {port!r}")
        mode = item.get("mode")
        if mode not in ("direct", "bus"):
            raise SettingsError(f"invalid mode for {host}:{port}: {mode!r}")
        channel = Channel(host, port, mode == "bus", str(item.get("name") or "").strip())
        if any(channel.url == other.url for other in channels):
            raise SettingsError(f"two channels have the same address and port: {host}:{port}")
        channels.append(channel)
    return Settings(
        # Only an explicit "false" opens the way to changes.
        read_only=options.get("read_only") is not False,
        channels=tuple(channels),
        update_interval=min(60, max(1, int(options.get("update_interval") or 5))),
        entity_language="fr" if options.get("entity_language") == "fr" else "en",
        log_level=str(options.get("log_level") or "info"),
    )


def load(path: Path) -> Settings:
    try:
        return parse(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as exc:
        raise SettingsError(f"the options cannot be read: {type(exc).__name__}") from exc
