# -*- coding: utf-8 -*-
"""Публичный тест меню занятий: выбор и парсинг."""
from modules.activity_menu import parse, prompt


def test_parse_keys():
    assert parse("zine") == "zine"
    assert parse("хочу drawing") == "drawing"
    assert parse("wait") == "wait"
    assert parse("непонятно") == "wait"


def test_prompt_contains_actions():
    text = prompt({"valence": 20, "label": "нормально"}, "мемы")
    for key in ("zine", "drawing", "blog", "reading", "music", "wait"):
        assert key in text
    assert "мемы" in text
