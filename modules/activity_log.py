# -*- coding: utf-8 -*-
"""Журнал каналов Анжелы: chat / game / blog / thoughts.

Не заменяет логи, а даёт короткую ленту событий по смыслу: что она делала,
в каком канале, когда. Хранится в logs/channels.jsonl.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "logs" / "channels.jsonl"
CHANNELS = ("chat", "game", "blog", "thoughts", "reading", "dreams", "system")


def log(channel: str, text: str, **meta) -> None:
    ch = channel if channel in CHANNELS else "system"
    text = (text or "").strip()
    if not text:
        return
    item = {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "channel": ch,
        "text": text[:1000],
        **{k: v for k, v in meta.items() if v is not None},
    }
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        with FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    except Exception:
        pass


def recent(channel: str | None = None, limit: int = 20) -> list[dict]:
    try:
        lines = FILE.read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    out = []
    for line in reversed(lines):
        try:
            item = json.loads(line)
        except Exception:
            continue
        if channel and item.get("channel") != channel:
            continue
        out.append(item)
        if len(out) >= limit:
            break
    return out
