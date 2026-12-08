# -*- coding: utf-8 -*-
"""Публичный тест: давление распознаётся по смыслу, не по одному слову."""
from modules.intent_gate import accuses_pressure


def test_pressure_accusation():
    assert accuses_pressure("ты меня опять анализируешь")
    assert accuses_pressure("это не вопрос, а давление")


def test_plain_text_is_not_pressure():
    assert not accuses_pressure("просто спросил, как дела")
