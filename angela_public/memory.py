# -*- coding: utf-8 -*-
"""Память v0.1: один JSON-файл, без RAG. Достаточно для демо."""
from __future__ import annotations

import json
from pathlib import Path


class JsonMemory:
    def __init__(self, data_dir: Path, limit: int = 40):
        self.path = Path(data_dir) / "chat.json"
        self.limit = limit
        self.messages: list[dict] = []
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    self.messages = loaded[-limit:]
            except Exception:
                self.messages = []

    def add(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})
        self.messages = self.messages[-self.limit:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.messages, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    def clear(self) -> None:
        self.messages = []
        if self.path.exists():
            self.path.unlink()
