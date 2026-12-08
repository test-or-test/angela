# -*- coding: utf-8 -*-
"""Публичный тест: старые self-priming реплики не попадают в промпт."""
from modules.history_clean import clean_history


def test_cleans_self_priming():
    msgs = [
        {"role": "user", "content": "привет"},
        {"role": "assistant", "content": "я не зеркало и не кукла"},
        {"role": "assistant", "content": "нормальный ответ"},
    ]
    out = clean_history(msgs)
    assert len(out) == 2
    assert out[1]["content"] == "нормальный ответ"
