# -*- coding: utf-8 -*-
"""Память v0.2: SQLite. Один файл, без ORM и внешних зависимостей."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path


class SqliteMemory:
    def __init__(self, data_dir: Path, limit: int = 40):
        self.path = Path(data_dir) / "angela.db"
        self.limit = limit
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "role TEXT NOT NULL,"
            "content TEXT NOT NULL,"
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.commit()
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS facts ("
            "key TEXT PRIMARY KEY,"
            "value TEXT NOT NULL,"
            "confidence REAL NOT NULL DEFAULT 0.6,"
            "source TEXT NOT NULL DEFAULT 'user',"
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS state ("
            "key TEXT PRIMARY KEY,"
            "value TEXT NOT NULL,"
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.commit()
        self._migrate_json(data_dir)

    def _migrate_json(self, data_dir: Path) -> None:
        old = Path(data_dir) / "chat.json"
        if not old.exists():
            return
        try:
            rows = json.loads(old.read_text(encoding="utf-8"))
            if not isinstance(rows, list) or not rows:
                return
            count = self._db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            if count:
                return
            for item in rows[-self.limit:]:
                self._db.execute(
                    "INSERT INTO messages(role, content) VALUES(?, ?)",
                    (str(item.get("role", "user")), str(item.get("content", ""))),
                )
            self._db.commit()
            old.rename(old.with_suffix(".json.migrated"))
        except Exception:
            pass

    @property
    def messages(self) -> list[dict]:
        with self._lock:
            cur = self._db.execute(
                "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?",
                (self.limit,),
            )
            rows = cur.fetchall()
        return [{"role": r, "content": c} for r, c in reversed(rows)]

    @property
    def facts(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT key, value, confidence, source, updated_at "
                "FROM facts ORDER BY updated_at DESC LIMIT 20"
            ).fetchall()
        return [
            {"key": k, "value": v, "confidence": c,
             "source": s, "updated_at": t}
            for k, v, c, s, t in rows
        ]

    def set_fact(self, key: str, value: str, confidence: float = 0.6,
                 source: str = "user") -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO facts(key, value, confidence, source, updated_at) "
                "VALUES(?, ?, ?, ?, CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET "
                "value=excluded.value, confidence=excluded.confidence, "
                "source=excluded.source, updated_at=CURRENT_TIMESTAMP",
                (key, value, confidence, source),
            )
            self._db.commit()

    def add(self, role: str, content: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO messages(role, content) VALUES(?, ?)",
                (role, content),
            )
            self._db.commit()
            # Не даём базе расти бесконечно: держим запас в 20x от окна.
            keep = max(self.limit * 20, 200)
            count = self._db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            if count > keep:
                self._db.execute(
                    "DELETE FROM messages WHERE id NOT IN "
                    "(SELECT id FROM messages ORDER BY id DESC LIMIT ?)",
                    (keep,),
                )
                self._db.commit()

    def clear(self) -> None:
        with self._lock:
            self._db.execute("DELETE FROM messages")
            self._db.commit()

    def get_state(self, key: str, default=None):
        with self._lock:
            row = self._db.execute(
                "SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_state(self, key: str, value: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO state(key, value, updated_at) VALUES(?, ?, CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
                "updated_at=CURRENT_TIMESTAMP",
                (key, str(value)),
            )
            self._db.commit()
