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

    def add(self, role: str, content: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO messages(role, content) VALUES(?, ?)",
                (role, content),
            )
            self._db.commit()

    def clear(self) -> None:
        with self._lock:
            self._db.execute("DELETE FROM messages")
            self._db.commit()
