# -*- coding: utf-8 -*-
"""Прозвища в обе стороны + подбор по настроению.

Не «одно прозвище руками», а механизм:
- как он её называет;
- как она его называет;
- после 3 повторов — в `profile.json`;
- у каждого прозвища накапливается диапазон настроения;
- в промпт идут только 3–5 подходящих к текущему состоянию.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "nicknames.json"
THRESHOLD = 3
AXES = ("valence", "arousal", "dominance", "trust", "intimacy")
# Дрейф настроения: точный диапазон — это не жёсткая стена, а ±10.
DRIFT = 10.0

_STOP = {
    "блядь", "бля", "сука", "хуй", "пизда", "долбаеб", "долбоёб", "идиот",
    "дурак", "ты", "он", "она", "это", "как", "что", "нет", "да",
}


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


def _norm(term: str) -> str:
    t = (term or "").strip().strip("«»\"'.,!?—- ").lower()
    if not t or t in _STOP:
        return ""
    if len(t) < 2 or len(t) > 40:
        return ""
    if not re.fullmatch(r"[а-яёa-z][а-яёa-z -]{1,39}", t):
        return ""
    return t


def _mood_now(user_id: int) -> dict:
    try:
        from modules.state_layer import snapshot
        s = snapshot(user_id)
        d = dict(s.mood or {})
        d["trust"] = s.trust
        d["intimacy"] = s.intimacy
        return d
    except Exception:
        return {}


def _update_range(item: dict, mood: dict | None) -> None:
    if not mood:
        return
    ranges = item.setdefault("ranges", {})
    for axis in AXES:
        v = mood.get(axis)
        if not isinstance(v, (int, float)):
            continue
        r = ranges.setdefault(axis, {"min": float(v), "max": float(v)})
        r["min"] = min(float(r["min"]), float(v))
        r["max"] = max(float(r["max"]), float(v))


def observe(user_id: int, term: str, direction: str, mood: dict | None = None) -> str:
    """direction: to_her (он её) / to_him (она его)."""
    t = _norm(term)
    if not t:
        return ""
    data = _load()
    bucket = data.setdefault(str(user_id), {}).setdefault(direction, {})
    item = bucket.setdefault(t, {"count": 0, "first": time.time(), "last": 0})
    item["count"] = int(item.get("count") or 0) + 1
    item["last"] = time.time()
    _update_range(item, mood if mood is not None else _mood_now(user_id))
    item["samples"] = int(item.get("samples") or 0) + (1 if mood is not None else 0)
    _save(data)
    if item["count"] >= THRESHOLD:
        _promote(user_id, t, direction)
    return t


def _promote(user_id: int, term: str, direction: str) -> None:
    try:
        from modules.user_profile import remember_her_nickname, remember_how_she_calls_him
        if direction == "to_him":
            remember_her_nickname(user_id, term)
        else:
            remember_how_she_calls_him(user_id, term)
    except Exception:
        pass


def _fit(item: dict, mood: dict) -> tuple[bool, float]:
    """(подходит, насколько близко). Нет диапазона — нейтрально подходит."""
    ranges = item.get("ranges") or {}
    if not ranges:
        return True, 999.0
    total = 0.0
    for axis, r in ranges.items():
        v = mood.get(axis)
        if not isinstance(v, (int, float)):
            continue
        lo, hi = float(r.get("min", 0)), float(r.get("max", 0))
        margin = max(DRIFT, (hi - lo) * 0.25)
        if v < lo - margin:
            total += (lo - margin - v)
        elif v > hi + margin:
            total += (v - hi - margin)
    return total <= 0, total


def prompt_block(user_id: int, mood: dict | None = None, limit: int = 5) -> str:
    mood = mood if mood is not None else _mood_now(user_id)
    data = _load().get(str(user_id), {})
    try:
        from modules.user_profile import load_profile
        profile = load_profile(user_id) or {}
    except Exception:
        profile = {}

    out = []
    for direction, key, label in (
        ("to_her", "how_calls_angela", "Он называет тебя"),
        ("to_him", "how_angela_calls_him", "Ты называешь его"),
    ):
        terms = [str(x) for x in (profile.get(key) or []) if str(x).strip()]
        items = data.get(direction, {}) if isinstance(data, dict) else {}
        # Если профиля нет — берём устойчивые термины из своего хранилища.
        if not terms:
            terms = [t for t, it in items.items()
                     if int(it.get("count") or 0) >= THRESHOLD]
        scored = []
        for term in terms:
            item = items.get(term.lower()) or {}
            fit, distance = _fit(item, mood)
            if fit:
                scored.append((distance, int(item.get("count") or 0), term))
        scored.sort(key=lambda x: (x[0], -x[1]))
        picked = [x[2] for x in scored[:limit]]
        if picked:
            out.append(label + ": " + ", ".join(f"«{x}»" for x in picked))

    if not out:
        return ""
    return ("\n".join(out)
            + "\nЭто ваш язык. Не выдумывай новые прозвища без повода.")


async def observe_her_async(user_id: int, text: str) -> None:
    """Фоном: как она назвала его в этой реплике."""
    try:
        from modules.address_monitor import detect_her
        term = await asyncio.to_thread(detect_her, text)
        if term:
            observe(user_id, term, "to_him", _mood_now(user_id))
    except Exception:
        pass
