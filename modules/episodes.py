# -*- coding: utf-8 -*-
"""Day episodes as dated evidence, not interpreted topics.

A card stores only his messages for that day (trimmed) and the date. No topic
extraction, no conflict classifier, no status to tune. The model reads the
evidence and interprets it at use time.

This is deliberately boring: one shape, no maintenance.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

BASE = Path(__file__).resolve().parent.parent
EPISODES_DIR = BASE / "memory" / "episodes"
EPISODE_VERSION = 3
MAX_MESSAGES = 6
MAX_CHARS = 260


def build_episode(messages: Iterable[dict], day: date) -> dict:
    messages = [m for m in (messages or []) if isinstance(m, dict)]
    user_texts = []
    for message in messages:
        if message.get("role") != "user":
            continue
        text = " ".join(str(message.get("content") or "").split())
        if text:
            user_texts.append(text[:MAX_CHARS])
    return {
        "version": EPISODE_VERSION,
        "date": day.isoformat(),
        "his_messages": user_texts[-MAX_MESSAGES:],
        "messages": len(messages),
    }


def _daily_path(user_id: int, day: date) -> Path:
    return BASE / "profiles" / str(user_id) / f"{day:%Y-%m-%d}.json"


def _load_daily(user_id: int, day: date) -> list[dict]:
    try:
        data = json.loads(_daily_path(user_id, day).read_text(encoding="utf-8"))
        messages = data.get("messages", [])
        return messages if isinstance(messages, list) else []
    except Exception:
        return []


def episode_for_day(user_id: int, day: date) -> dict | None:
    path = EPISODES_DIR / str(user_id) / f"{day:%Y-%m-%d}.json"
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            if cached.get("version") == EPISODE_VERSION:
                return cached
        except Exception:
            pass
    messages = _load_daily(user_id, day)
    if not messages:
        return None
    episode = build_episode(messages, day)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass
    return episode


def episode_block(user_id: int, days: int = 3, today: date | None = None) -> str:
    today = today or date.today()
    lines: list[str] = []
    for offset in range(1, days + 1):
        day = today - timedelta(days=offset)
        episode = episode_for_day(user_id, day)
        if not episode:
            continue
        his = episode.get("his_messages") or []
        if not his:
            continue
        label = "вчера" if offset == 1 else f"{day:%d.%m}"
        quoted = " | ".join(f"«{t}»" for t in his[-4:])
        lines.append(f"- {label}: он писал: {quoted}")
    if not lines:
        return ""
    return (
        "ПРОШЛЫЕ ЭПИЗОДЫ (это ЕГО слова из прошлых дней, не твои и не текущая "
        "беседа; не цитируй их как сегодняшние, можешь сказать «вчера» или "
        "«в прошлый раз»):\n"
        + "\n".join(lines)
    )
