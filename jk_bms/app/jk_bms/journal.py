"""What the app has been doing, kept across restarts, without any secret."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

LOGGER = logging.getLogger("jk_bms")
KEEP_DAYS, KEEP_ENTRIES = 30, 10_000
PAGE = 50
CATEGORIES = ("app", "battery", "change", "security")
LEVELS = {"info": logging.INFO, "warning": logging.WARNING, "error": logging.ERROR}


class Journal:
    def __init__(self, path: Path, keep_days: int = KEEP_DAYS, keep_entries: int = KEEP_ENTRIES):
        self._path, self._days, self._entries = path, keep_days, keep_entries
        self._lock = threading.Lock()
        try:
            self._db = self._open()
        except sqlite3.OperationalError as exc:  # full disk, no permission: the file itself may well be good
            LOGGER.error("The activity journal cannot be opened, and is kept in memory until the restart: %s", exc)
            self._path = ":memory:"
            self._db = self._open()
        except sqlite3.DatabaseError:  # it is only a journal: better a new one than no app
            LOGGER.warning("The activity journal was damaged: starting a new one")
            path.unlink()
            self._db = self._open()

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, check_same_thread=False)
        try:
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY AUTOINCREMENT, epoch REAL NOT NULL,"
                       " at TEXT NOT NULL, category TEXT NOT NULL, event TEXT NOT NULL, level TEXT NOT NULL,"
                       " battery TEXT NOT NULL, details TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS kept (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.commit()
        except sqlite3.DatabaseError:
            db.close()
            raise
        return db

    def record(self, category: str, event: str, level: str = "info", battery: str = "", **details) -> None:
        """Never raises: the journal must not stop the app from reading the batteries."""
        LOGGER.log(LEVELS[level], "%s%s%s", event, f" [{battery}]" if battery else "",
                   "".join(f" {k}={v}" for k, v in details.items()))
        now = time.time()
        row = (now, datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"), category, event, level,
               battery, json.dumps(details, ensure_ascii=False))
        try:
            with self._lock, self._db as db:
                db.execute("INSERT INTO activity(epoch,at,category,event,level,battery,details) VALUES(?,?,?,?,?,?,?)",
                           row)
                db.execute("DELETE FROM activity WHERE epoch < ? OR id <= (SELECT MAX(id) FROM activity) - ?",
                           (now - 86_400 * self._days, self._entries))
        except sqlite3.Error as exc:
            LOGGER.error("The activity journal could not be written: %s", type(exc).__name__)

    def page(self, before: int | None = None, category: str | None = None) -> dict:
        """The newest first; ``next`` is what to pass as ``before`` for the older ones."""
        where, values = ["1"], []
        if before is not None:
            where.append("id < ?")
            values.append(before)
        if category in CATEGORIES:
            where.append("category = ?")
            values.append(category)
        with self._lock:
            rows = self._db.execute(
                f"SELECT id,at,category,event,level,battery,details FROM activity WHERE {' AND '.join(where)}"
                " ORDER BY id DESC LIMIT ?", (*values, PAGE + 1)).fetchall()
        found = [{"at": at, "category": cat, "event": event, "level": level, "battery": battery,
                  "details": json.loads(details)} for _, at, cat, event, level, battery, details in rows[:PAGE]]
        return {"entries": found, "next": rows[PAGE - 1][0] if len(rows) > PAGE else None}

    def recall(self, name: str, default):
        with self._lock:
            row = self._db.execute("SELECT value FROM kept WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else default

    def keep(self, name: str, value) -> None:
        try:
            with self._lock, self._db as db:
                db.execute("INSERT OR REPLACE INTO kept VALUES(?,?)", (name, json.dumps(value)))
        except sqlite3.Error as exc:
            LOGGER.error("The app data could not be written: %s", type(exc).__name__)

    def close(self) -> None:
        with self._lock:
            self._db.close()
