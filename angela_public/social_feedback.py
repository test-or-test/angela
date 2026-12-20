# -*- coding: utf-8 -*-
"""Feedback loop: did her last tone land, land wrong, or miss?

Pure logic. The state/intent classifier supplies the current reaction; this
module turns it into a small, explicit calibration hint for the next prompt.
No network, no storage, no personal data.
"""
from __future__ import annotations

_POSITIVE_STATES = ("шутка",)
_NEGATIVE_STATES = ("раздражение", "грусть", "тревога")
_POSITIVE_INTENTS = ("подъёб",)
_NEGATIVE_INTENTS = ("жалоба",)


def outcome_kind(his_state: str, his_intent: str) -> str:
    """Return ``зашло`` / ``задел`` / ``мимо`` from the person's reaction."""
    state = his_state or ""
    intent = his_intent or ""
    if intent in _POSITIVE_INTENTS or state in _POSITIVE_STATES:
        return "зашло"
    if state in _NEGATIVE_STATES or intent in _NEGATIVE_INTENTS:
        return "задел"
    return "мимо"


def calibration_hint(outcomes, window: int = 5) -> str:
    """One short tone hint, only when the signal is explicit."""
    recent = [o for o in (outcomes or [])[-window:] if o in ("зашло", "задел", "мимо")]
    if len(recent) < 3:
        return ""
    ok = recent.count("зашло")
    bad = recent.count("задел")
    if bad >= 2 and bad > ok:
        return ("В последние ответы резкость чаще задевала, чем заходила "
                f"({bad} из {len(recent)}) — говори мягче, не огрызайся на обычные вопросы.")
    if ok >= 2 and ok > bad:
        return f"В последние ответы подъёбы заходили ({ok} из {len(recent)}) — этот тон ок."
    return ""
