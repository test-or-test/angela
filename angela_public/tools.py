# -*- coding: utf-8 -*-
"""Простые инструменты v0.1. Текстовый протокол, без function calling."""
from __future__ import annotations

import re
from datetime import datetime

_MARK = re.compile(r"\[TOOL:([a-zA-Z_]+)(?:\s+([^\]]*))?\]")


class ToolBox:
    def __init__(self, rag=None):
        self.rag = rag

    def names(self) -> list[str]:
        return ["time", "remember", "search"]

    def run(self, name: str, arg: str = "") -> str:
        if name == "time":
            return datetime.now().strftime("%Y-%m-%d %H:%M")
        if name == "remember" and self.rag is not None:
            self.rag.add(arg, source="tool")
            return "запомнила"
        if name == "search" and self.rag is not None:
            rows = self.rag.search(arg)
            return "\n".join(r["content"][:200] for r in rows) or "пусто"
        return f"неизвестный инструмент: {name}"

    def prompt_block(self) -> str:
        return (
            "ИНСТРУМЕНТЫ. Если нужен инструмент, ответь ровно одной строкой:\n"
            "[TOOL:time]\n"
            "[TOOL:remember текст]\n"
            "[TOOL:search запрос]\n"
            "После ответа инструмента ответь человеку обычным текстом."
        )


def take_tool_call(text: str):
    """Вернуть (clean_text, name, arg) или (text, None, None)."""
    m = _MARK.search(text or "")
    if not m:
        return text, None, None
    clean = _MARK.sub("", text).strip()
    return clean, m.group(1), (m.group(2) or "").strip()


def strip_markers(text: str) -> str:
    return _MARK.sub("", text or "").strip()
