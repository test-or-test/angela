# -*- coding: utf-8 -*-
"""Публичный тест хелперов персоны: время, surface-кэш, обёртка памяти."""
from angela_core.persona_helpers import _mem_block, _surface_once, get_time_context


def test_time_context_has_weekday():
    ctx = get_time_context()
    assert ctx["weekday"]
    assert ctx["time"]
    assert ctx["date"]


def test_surface_once_suppresses_repeat():
    _surface_once("tag", "одинаковый текст", cooldown=60)
    assert _surface_once("tag", "одинаковый текст", cooldown=60) == ""
    assert _surface_once("tag", "новый текст", cooldown=60) == "новый текст"


def test_mem_block_is_background():
    text = _mem_block("ПАМЯТЬ", "старый факт")
    assert "НЕ ЗАДАНИЕ" in text
    assert "НЕ отвечай" in text
