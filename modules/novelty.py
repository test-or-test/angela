# -*- coding: utf-8 -*-
"""Semantic duplicate check for her conclusions/discoveries."""
from __future__ import annotations

import re

_W = re.compile(r"[а-яa-z0-9]{4,}")


def _keys(text: str) -> set[str]:
    # Грубые основы: «ритейл/ритейла», «панк/панка» совпадут.
    return {w[:5] for w in _W.findall((text or "").lower().replace("ё", "е"))}


def similar(a: str, b: str, threshold: float = 0.5) -> bool:
    ka, kb = _keys(a), _keys(b)
    if len(ka) < 4 or len(kb) < 4:
        return False
    return len(ka & kb) / min(len(ka), len(kb)) >= threshold


def find_duplicate(text: str, recent: list[str], threshold: float = 0.5) -> str | None:
    for old in reversed(recent):
        if similar(text, old, threshold):
            return old
    return None
