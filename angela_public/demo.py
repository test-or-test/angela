# -*- coding: utf-8 -*-
"""Демо-данные: вымышленный пользователь, без личных данных."""
from __future__ import annotations

from pathlib import Path

from .store import SqliteMemory

DEMO_FACTS = {
    "name": "Демо",
    "likes": "ночной город и гитары",
    "works": "на вымышленной работе",
}


def seed(data_dir: Path) -> None:
    memory = SqliteMemory(data_dir)
    if not memory.messages:
        memory.add("user", "Привет. Это демо-разговор.")
        memory.add("assistant", "Привет. Я демо-персона. Можно проверять память.")
    for key, value in DEMO_FACTS.items():
        memory.set_fact(key, value, confidence=0.4, source="demo")
