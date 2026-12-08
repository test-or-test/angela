# -*- coding: utf-8 -*-
"""Публичный тест сна: окно, пробуждение, долг."""
import json

from modules import sleep_state as s


def test_sleep_window():
    from datetime import datetime
    assert s.in_sleep_window(datetime(2026, 12, 8, 23, 30))
    assert s.in_sleep_window(datetime(2026, 12, 8, 5, 0))
    assert not s.in_sleep_window(datetime(2026, 12, 8, 12, 0))


def test_message_wakes_and_marks_night(monkeypatch, tmp_path):
    monkeypatch.setattr(s, "FILE", tmp_path / "sleep.json", raising=False)
    s._save({})
    # Ночь: сообщение должно разбудить и выставить awake_night.
    monkeypatch.setattr(s, "in_sleep_window", lambda now=None: True)
    d = s.note_message(1)
    assert d["awake_night"] is True
    assert s.status()["awake_night"] is True
