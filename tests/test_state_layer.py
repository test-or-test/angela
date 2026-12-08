# -*- coding: utf-8 -*-
"""Публичный тест единого снимка состояния."""
from modules import state_layer as s


def test_snapshot_is_one_read_model(monkeypatch):
    monkeypatch.setattr(s, "_mood", lambda uid: ({"valence": 20, "arousal": 30}, "нормально"))
    monkeypatch.setattr(s, "_drives", lambda: ({"curiosity": 40}, []))
    monkeypatch.setattr(s, "_grudge", lambda uid: (1, 0.5))
    monkeypatch.setattr(s, "_relationship", lambda uid: (70, 80))
    monkeypatch.setattr(s, "_activity", lambda: "не в игре")
    snap = s.snapshot(1)
    assert snap.mood["valence"] == 20
    assert snap.trust == 70
    assert snap.intimacy == 80
    assert snap.grudge_stage == 1
