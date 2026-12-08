# -*- coding: utf-8 -*-
"""Меню занятий: не только «поискать», но и «сделать».

Модель выбирает одно действие из короткого списка, а не получает случайный
шум. Это её выбор, но с реальными вариантами.
"""
from __future__ import annotations

import re

MENU = (
    ("zine", "продолжить зин: выбрать тему или написать часть"),
    ("drawing", "нарисовать что-то своё"),
    ("blog", "написать черновик поста"),
    ("reading", "почитать/поискать тему"),
    ("music", "послушать музыку"),
    ("wait", "подождать, если не хочется"),
)

_KEYS = {k for k, _ in MENU}


def prompt(mood: dict, zine_status: str = "") -> str:
    lines = [
        "Ты — Анжела. Сейчас у тебя свободное время, никто не пишет.",
        "Настроение: " + str(mood.get("label") or mood.get("valence", "")),
        "Что можно поделать:",
    ]
    for key, desc in MENU:
        if key == "zine" and zine_status:
            desc += f" (сейчас: {zine_status})"
        lines.append(f"- {key}: {desc}")
    lines += [
        "",
        "Выбери ОДНО действие. Не выбирай wait, если есть желание что-то сделать.",
        "Верни ТОЛЬКО ключ: " + ", ".join(k for k, _ in MENU),
    ]
    return "\n".join(lines)


def parse(raw: str) -> str:
    low = (raw or "").lower()
    for key in _KEYS:
        if re.search(rf"\b{re.escape(key)}\b", low):
            return key
    return "wait"


async def choose_activity(llm, mood: dict, zine_status: str = "") -> str:
    try:
        raw = await llm(prompt(mood, zine_status))
        return parse(raw)
    except Exception:
        return "wait"
