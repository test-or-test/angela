# -*- coding: utf-8 -*-
"""Публичный тест эпизодов: карточка дня и блок прошлых слов."""
from datetime import date

from modules import episodes as e


def test_build_episode_keeps_only_his_messages():
    msgs = [
        {"role": "user", "content": "привет"},
        {"role": "assistant", "content": "не попадает"},
        {"role": "user", "content": "как дела"},
    ]
    card = e.build_episode(msgs, date(2026, 12, 8))
    assert card["his_messages"] == ["привет", "как дела"]
    assert card["messages"] == 3


def test_episode_block_quotes_his_words(monkeypatch):
    monkeypatch.setattr(
        e, "episode_for_day",
        lambda uid, day: {"his_messages": ["вчерашняя фраза"]},
        raising=False,
    )
    text = e.episode_block(1, days=1, today=date(2026, 12, 8))
    assert "вчерашняя фраза" in text
    assert "ПРОШЛЫЕ ЭПИЗОДЫ" in text
