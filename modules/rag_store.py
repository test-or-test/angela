# -*- coding: utf-8 -*-
"""Публичное ядро RAG: SQLite FTS5 без личных данных.

Полный `modules.memory_rag` завязан на `working_memory` (путь, лок, модель
эмбеддингов). Здесь — переносимое ядро: схема, запись и полнотекстовый поиск.
Вектора и приватная база подключаются отдельно.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List


class RAGStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                collection TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
                content, collection, metadata, tokenize='trigram'
            );
            """
        )
        self.conn.commit()

    def add(self, collection: str, content: str, metadata: dict | None = None) -> int:
        cur = self.conn.execute(
            "INSERT INTO documents(collection, content, metadata) VALUES (?,?,?)",
            (collection, content, json.dumps(metadata or {}, ensure_ascii=False)),
        )
        rid = int(cur.lastrowid)
        self.conn.execute(
            "INSERT INTO documents_fts(rowid, content, collection, metadata) VALUES (?,?,?,?)",
            (rid, content, collection, json.dumps(metadata or {}, ensure_ascii=False)),
        )
        self.conn.commit()
        return rid

    def search(self, query: str, collection: str | None = None, limit: int = 5) -> List[Dict[str, Any]]:
        if not query.strip():
            return []
        # FTS5 MATCH не принимает произвольную строку: кавычка/OR/звёздочка
        # роняют запрос. Оборачиваем весь запрос в кавычки и экранируем ".
        safe = '"' + query.replace('"', '""') + '"'
        sql = ("SELECT d.id, d.collection, d.content, d.metadata "
               "FROM documents_fts f JOIN documents d ON d.id = f.rowid "
               "WHERE documents_fts MATCH ?")
        args: list[Any] = [safe]
        if collection:
            sql += " AND d.collection = ?"
            args.append(collection)
        sql += " ORDER BY rank LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.conn.execute(sql, args)]

    def close(self) -> None:
        self.conn.close()
