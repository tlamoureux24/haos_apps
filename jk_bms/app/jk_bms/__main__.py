"""Starts everything, then waits for Home Assistant to say stop."""

from __future__ import annotations

import logging
import signal
import sys
import threading
from datetime import datetime
from pathlib import Path

from . import PRODUCT
from .hub import Hub
from .journal import Journal
from .mqtt import Publisher
from .settings import SettingsError, load
from .web import Page, serve

LOGGER = logging.getLogger("jk_bms")
DATA = Path("/data")


class Formatter(logging.Formatter):
    def formatTime(self, record, datefmt=None) -> str:
        return datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="seconds")


def set_up_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(Formatter(f"%(asctime)s [{PRODUCT}] %(levelname)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main(data: Path = DATA) -> int:
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    set_up_logging()
    try:
        settings = load(data / "options.json")
    except SettingsError as exc:
        LOGGER.error("Invalid configuration: %s", exc)
        return 1
    logging.getLogger().setLevel(settings.log_level.upper())
    journal = Journal(data / "jk_bms.db")
    journal.record("app", "app_started")
    if journal.recall("read_only", None) != settings.read_only:
        journal.record("security", "read_only_on" if settings.read_only else "read_only_off",
                       "info" if settings.read_only else "warning")
        journal.keep("read_only", settings.read_only)
    if not settings.channels:
        LOGGER.warning("No channel is configured: add those of the converter in the Configuration tab")
    hub = Hub(settings, journal)
    publisher = Publisher(settings, hub, journal)
    server = serve(Page(hub, journal, lambda: publisher.connected))
    hub.start()
    publisher.start()
    while not stop.wait(1.0):
        hub.watch()
    journal.record("app", "app_stopping")
    hub.stop()
    publisher.stop()
    server.shutdown()
    journal.close()
    return 0


sys.exit(main())
