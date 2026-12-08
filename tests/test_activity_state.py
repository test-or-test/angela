# -*- coding: utf-8 -*-
"""Публичный тест: activity_state хранит занятие и умеет остановить."""
from modules import activity_state as a


def test_start_and_stop(monkeypatch, tmp_path):
    monkeypatch.setattr(a, "FILE", tmp_path / "activity.json", raising=False)
    a.start("reading", "test")
    assert a.current()["activity"] == "reading"
    a.stop("done")
    assert a.current()["activity"] == "idle"


def test_unknown_activity_becomes_idle(monkeypatch, tmp_path):
    monkeypatch.setattr(a, "FILE", tmp_path / "activity.json", raising=False)
    a.start("нет-такого", "test")
    assert a.current()["activity"] == "idle"
