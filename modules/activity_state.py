# -*- coding: utf-8 -*-
"""Activity state: what she is doing now, separate from chat.

Activities are leisure/occupation (game, drawing, blog, music, idle). Mood
suggests what she wants; the activity is not a chat mode and not a timer.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "activity.json"
ACTIVITIES = ("idle", "game", "drawing", "blog", "music", "reading", "zine")


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict) -> None:
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def wants(mood: dict | None = None) -> str:
    """Настроение -> желаемое занятие (не приказ)."""
    m = mood or {}
    v = float(m.get("valence", 0) or 0)
    a = float(m.get("arousal", 0) or 0)
    c = float(m.get("curiosity", 0) or 0)
    if v <= -25 and a >= 45:
        return "music"
    if c >= 45 and v >= -10:
        return "reading"
    if c >= 55:
        return "drawing"
    if a >= 55:
        return "game"
    if v >= 20 and c >= 35:
        return "blog"
    return "idle"


def start(activity: str, reason: str = "") -> dict:
    act = activity if activity in ACTIVITIES else "idle"
    data = {
        "activity": act,
        "started": time.time(),
        "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "reason": reason,
    }
    _save(data)
    try:
        from modules.activity_log import log as _log
        _log("system", f"activity: {act}", reason=reason)
    except Exception:
        pass
    return data


def stop(reason: str = "") -> dict:
    data = _load()
    old = data.get("activity") or "idle"
    data.update({"activity": "idle", "stopped": time.time(),
                 "stopped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "stop_reason": reason})
    _save(data)
    try:
        from modules.activity_log import log as _log
        _log("system", f"activity stop: {old}", reason=reason)
    except Exception:
        pass
    return data


def current() -> dict:
    data = _load()
    if data.get("started") and data.get("activity") not in (None, "idle"):
        data["minutes"] = round((time.time() - float(data["started"])) / 60, 1)
    return data
