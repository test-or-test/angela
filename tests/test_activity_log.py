# -*- coding: utf-8 -*-
"""Публичный тест журнала каналов."""
from modules import activity_log as a


def test_log_and_recent(monkeypatch, tmp_path):
    monkeypatch.setattr(a, "FILE", tmp_path / "channels.jsonl", raising=False)
    a.log("chat", "привет")
    a.log("game", "ход")
    a.log("bad", "система")
    rows = a.recent(limit=10)
    assert rows[0]["channel"] == "system"
    assert any(r["channel"] == "chat" for r in rows)
    assert a.recent("game", limit=5)[0]["text"] == "ход"
