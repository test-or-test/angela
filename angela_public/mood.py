# -*- coding: utf-8 -*-
"""Куб настроения v0.1: оси, обновление по реплике, снимок для промпта."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

AXES = ("valence", "arousal", "dominance", "curiosity", "conscience",
        "trust", "intimacy")
DEFAULTS = {
    "valence": 50, "arousal": 45, "dominance": 50,
    "curiosity": 55, "conscience": 50, "trust": 0, "intimacy": 0,
}
_POS = re.compile(r"\b(любл|спасиб|хорош|рад|нрав|обним|скуча|нежн|крут)", re.I)
_NEG = re.compile(r"\b(устал|плох|бесит|ненавиж|груст|злюсь|обид|тяжел|хуйн)", re.I)


def _clamp(x: float) -> float:
    return max(0.0, min(100.0, x))


@dataclass
class Mood:
    store: object
    values: dict

    @classmethod
    def load(cls, store) -> "Mood":
        raw = store.get_state("mood")
        values = dict(DEFAULTS)
        if raw:
            try:
                loaded = json.loads(raw)
                for k in AXES:
                    if k in loaded:
                        values[k] = float(loaded[k])
            except Exception:
                pass
        return cls(store, values)

    def observe(self, text: str) -> None:
        delta = 0.0
        if _POS.search(text or ""):
            delta += 2.0
        if _NEG.search(text or ""):
            delta -= 2.0
        self.values["valence"] = _clamp(self.values["valence"] + delta)
        self.values["arousal"] = _clamp(self.values["arousal"] + (1 if delta else 0))
        self.values["trust"] = _clamp(self.values["trust"] + (1 if delta > 0 else 0))
        self.store.set_state("mood", json.dumps(self.values, ensure_ascii=False))

    def block(self) -> str:
        v = " ".join(f"{k}={round(self.values[k])}" for k in AXES)
        return (
            "ТВОЁ СОСТОЯНИЕ (это твои оси, не факты о нём; не выдумывай причины):\n"
            + v
        )

    def snapshot(self) -> dict:
        return {k: round(self.values[k], 1) for k in AXES}
