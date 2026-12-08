# -*- coding: utf-8 -*-
"""Публичный тест решающего слоя: valence и выбор действия без модели."""
from modules.decision_engine import DecisionEngine, valence_rules


def test_valence_rules():
    assert valence_rules("я тебя люблю")["value"] == 4
    assert valence_rules("ты тупой")["value"] == 0
    assert valence_rules("просто поговорили")["value"] == 2


def test_choose_action_prefers_sleep_when_tired():
    e = DecisionEngine(backend="rules")
    action = e.choose_action(
        {"social": 50, "order": 50, "curiosity": 50, "creativity": 50},
        ["reply", "wait", "reading"],
        {"tired": True},
    )
    assert action in ("wait", "sleep")
