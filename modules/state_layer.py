# -*- coding: utf-8 -*-
"""One read-only state snapshot for Angela.

Mood, drives, grudge, relationship and current activity still live in
separate modules. This layer does not replace their writers yet; it gives one
canonical read model so the prompt and future policy ask the same question
once instead of guessing from old text.

No writes. No model calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class StateSnapshot:
    user_id: int
    mood: dict[str, Any] = field(default_factory=dict)
    mood_label: str = ""
    drives: dict[str, float] = field(default_factory=dict)
    wants: list[dict[str, Any]] = field(default_factory=list)
    grudge_stage: int = 0
    grudge_level: float = 0.0
    trust: int = 0
    intimacy: int = 0
    activity: str = ""
    updated_at: str = ""


def _mood(user_id: int) -> tuple[dict[str, Any], str]:
    try:
        from telegram.mood import get_mood_instance
        m = get_mood_instance()
        cube = dict(m.get_user_cube(user_id) or {})
        label = ""
        try:
            label = str(m.get_mood_description() or "")
        except Exception:
            label = ""
        return {
            "valence": round(float(cube.get("valence", 0)), 1),
            "arousal": round(float(cube.get("arousal", 0)), 1),
            "dominance": round(float(cube.get("dominance", 0)), 1),
            "curiosity": round(float(cube.get("curiosity", 0)), 1),
            "conscience": round(float(cube.get("conscience", 0)), 1),
            "trust": int(cube.get("trust", 0)),
            "intimacy": int(cube.get("intimacy", 0)),
        }, label
    except Exception:
        return {}, ""


def _drives() -> tuple[dict[str, float], list[dict[str, Any]]]:
    try:
        from modules.life_core import LifeCore
        summary = LifeCore().summary()
        return dict(summary.get("drives") or {}), list(summary.get("wants") or [])
    except Exception:
        return {}, []


def _grudge(user_id: int) -> tuple[int, float]:
    try:
        from telegram.social_grudge import get_effective_grudge
        stage, level, _, _ = get_effective_grudge(user_id)
        return int(stage), float(level)
    except Exception:
        return 0, 0.0


def _relationship(user_id: int) -> tuple[int, int]:
    try:
        from modules.longterm_relationships import get_relationship
        rel = get_relationship(user_id) or {}
        return int(rel.get("trust", 0)), int(rel.get("intimacy", 0))
    except Exception:
        return 0, 0


def _activity() -> str:
    try:
        from game import angela_game as game
        if not game.is_running():
            return "не в игре"
        context = str((game.snapshot() or {}).get("context") or "")
        return f"в игре ({context})" if context else "в игре"
    except Exception:
        return ""


def snapshot(user_id: int) -> StateSnapshot:
    mood, mood_label = _mood(user_id)
    drives, wants = _drives()
    grudge_stage, grudge_level = _grudge(user_id)
    rel_trust, rel_intimacy = _relationship(user_id)
    return StateSnapshot(
        user_id=user_id,
        mood=mood,
        mood_label=mood_label,
        drives=drives,
        wants=wants,
        grudge_stage=grudge_stage,
        grudge_level=grudge_level,
        trust=int(mood.get("trust", rel_trust)),
        intimacy=int(mood.get("intimacy", rel_intimacy)),
        activity=_activity(),
        updated_at=datetime.now().isoformat(timespec="seconds"),
    )


def state_block(user_id: int) -> str:
    s = snapshot(user_id)
    mood = s.mood
    drive_names = {
        "curiosity": "любопытство", "social": "общение", "intimacy": "близость",
        "autonomy": "свобода", "competence": "умение", "play": "игра",
        "order": "порядок", "creativity": "творчество",
    }
    top = sorted(s.drives.items(), key=lambda kv: kv[1])[:2]
    parts = []
    if mood:
        parts.append(
            f"настроение {mood.get('valence', 0):.0f}/{mood.get('arousal', 0):.0f}"
            f" (доминирование {mood.get('dominance', 0):.0f},"
            f" любопытство {mood.get('curiosity', 0):.0f},"
            f" совесть {mood.get('conscience', 0):.0f}),"
            f" доверие {s.trust}, близость {s.intimacy}"
        )
        if s.mood_label:
            parts.append(f"фон: {s.mood_label}")
    if top:
        parts.append("тянет: " + ", ".join(
            f"{drive_names.get(k, k)} {v:.0f}" for k, v in top))
    if s.grudge_stage:
        parts.append(f"обида {s.grudge_level:.1f}/5 (стадия {s.grudge_stage})")
    if s.activity:
        parts.append(s.activity)
    if not parts:
        return ""
    return "СОСТОЯНИЕ (единый снимок): " + "; ".join(parts) + "."
