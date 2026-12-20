# -*- coding: utf-8 -*-
"""Sleep quality and morning tone.

Pure logic: a night's duration, wake count, sleepless flag and dream type
become a small quality label and a morning tone hint. The caller applies the
effect to mood; this module only computes it.
"""
from __future__ import annotations

DREAM_TYPES = ("приятный", "нейтральный", "тревожный", "кошмар")


def sleep_quality(*, duration_h: float, woken: int, sleepless: bool,
                  dream_type: str | None = None) -> str:
    """Return ``good`` / ``normal`` / ``bad`` for one night."""
    if sleepless:
        return "bad"
    if dream_type == "кошмар":
        return "bad"
    if duration_h < 5 or woken >= 2:
        return "bad"
    if duration_h >= 7 and woken == 0 and dream_type != "тревожный":
        return "good"
    if dream_type == "приятный" and woken <= 1:
        return "good"
    return "normal"


def morning_grievance(quality: str, valence: float) -> tuple[str, bool]:
    """Return ``(tone, grievance_at_waker)`` for the following morning."""
    if quality == "good":
        return ("none", False)
    if quality == "bad" and valence <= -30:
        return ("conflict", True)
    return ("grumble", False)


def morning_mood_effect(quality: str) -> dict:
    """Small global mood shift for the morning."""
    if quality == "good":
        return {"valence": 6, "arousal": -5}
    if quality == "bad":
        return {"valence": -7, "arousal": 8}
    return {"valence": -3, "arousal": 3}


def target_shift() -> dict:
    """Small shift for the person who woke her."""
    return {"valence": -8}
