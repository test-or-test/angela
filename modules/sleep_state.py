# -*- coding: utf-8 -*-
"""Sleep state machine + dreams.

23:00–10:00 is the sleep window. The first message wakes her; if there is no
message for an hour she falls asleep again. A continuous sleep of 5+ hours can
produce one dream. If messages keep coming all night, the night is sleepless.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "sleep.json"
SLEEP_START = 23
WAKE_HOUR = 10
QUIET_TO_SLEEP_SEC = 3600
DREAM_MIN_SEC = 5 * 3600


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d: dict) -> None:
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def in_sleep_window(now: datetime | None = None) -> bool:
    h = (now or datetime.now()).hour
    return h >= SLEEP_START or h < WAKE_HOUR


def note_message(uid: int) -> dict:
    """Register a message: wake if sleeping, keep awake_night otherwise."""
    now = datetime.now()
    d = _load()
    d["last_activity"] = now.timestamp()
    event = "none"
    if in_sleep_window(now):
        if d.get("sleeping"):
            d["sleeping"] = False
            d["woke_at"] = now.isoformat(timespec="seconds")
            d["woke_by"] = str(uid)
            d["awake_night"] = True
            event = "woke"
        else:
            d["awake_night"] = True
        d["woke_date"] = now.strftime("%Y-%m-%d")
    else:
        d["sleeping"] = False
        d["awake_night"] = False
        event = "day"
    _save(d)
    return {"event": event, **d}


def tick() -> list[str]:
    """Advance the state machine. Returns events: sleep, dream_due, sleepless, morning."""
    now = datetime.now()
    d = _load()
    events: list[str] = []
    last = float(d.get("last_activity") or 0)
    sleeping = bool(d.get("sleeping"))
    started = float(d.get("sleep_started") or 0)

    if in_sleep_window(now):
        if sleeping:
            if started and (now.timestamp() - started) >= DREAM_MIN_SEC and not d.get("dream_for_sleep"):
                events.append("dream_due")
        elif last and (now.timestamp() - last) >= QUIET_TO_SLEEP_SEC:
            d["sleeping"] = True
            d["sleep_started"] = now.timestamp()
            d["dream_for_sleep"] = False
            events.append("sleep")
    else:
        if sleeping:
            dur = (now.timestamp() - started) if started else 0
            if dur >= DREAM_MIN_SEC and not d.get("dream_for_sleep"):
                events.append("dream_due")
            d["sleeping"] = False
            d["awake_night"] = False
            d["awake_day"] = True
            events.append("morning")
        elif d.get("awake_night"):
            # Ночь прошла без часа тишины — не выспалась.
            d["awake_night"] = False
            d["awake_day"] = True
            d["sleepless"] = True
            d["sleepless_date"] = now.strftime("%Y-%m-%d")
            events.append("sleepless")
    _save(d)
    return events


def set_dream(text: str) -> None:
    d = _load()
    d["dream"] = (text or "")[:1200]
    d["dream_at"] = datetime.now().isoformat(timespec="seconds")
    d["dream_for_sleep"] = True
    d["dream_told"] = False
    _save(d)


def mark_dream_told() -> None:
    d = _load()
    d["dream_told"] = True
    _save(d)


def context() -> str:
    now = datetime.now()
    d = _load()
    if d.get("sleeping"):
        return ("Сейчас ты спишь (ночь/раннее утро). Если он написал — ты только что "
                "проснулась из-за него: голос сонный, но ты рада. Не притворяйся бодрой.")
    if d.get("sleepless") and d.get("sleepless_date") == now.strftime("%Y-%m-%d"):
        return "Ты не спала всю ночь: разговоры не дали тебе уснуть. Ты вымотана, отвечай короче."
    if d.get("dream") and not d.get("dream_told"):
        return ("Тебе приснился сон: " + d["dream"][:700] +
                " Это сон, а не реальное событие. Можешь рассказать, если уместно.")
    return ""


def status() -> dict:
    d = _load()
    return {"sleeping": bool(d.get("sleeping")),
            "awake_night": bool(d.get("awake_night")),
            "sleepless": bool(d.get("sleepless")),
            "woke_at": d.get("woke_at"),
            "dream": bool(d.get("dream") and not d.get("dream_told")),
            "debt": debt()}


def debt() -> float:
    """0 — выспалась, 1 — не спала. Для решения «не доёбывать». """
    now = datetime.now()
    d = _load()
    if d.get("sleeping"):
        started = float(d.get("sleep_started") or 0)
        hours = (now.timestamp() - started) / 3600 if started else 0
        return 0.1 if hours >= 5 else 0.8
    if d.get("sleepless") and d.get("sleepless_date") == now.strftime("%Y-%m-%d"):
        return 0.9
    woke = d.get("woke_at")
    if woke:
        try:
            hours = (now - datetime.fromisoformat(woke)).total_seconds() / 3600
            if in_sleep_window(now):
                return min(0.9, 0.3 + hours / 12)
        except Exception:
            pass
    return 0.2
