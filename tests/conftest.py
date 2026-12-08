# -*- coding: utf-8 -*-
"""Изоляция: публичные тесты не пишут в логи/состояние репозитория."""
import pytest


@pytest.fixture(autouse=True)
def isolate_public_paths(tmp_path, monkeypatch):
    try:
        import modules.activity_log as al
        monkeypatch.setattr(al, "FILE", tmp_path / "channels.jsonl", raising=False)
    except Exception:
        pass
    try:
        import modules.activity_state as a
        monkeypatch.setattr(a, "FILE", tmp_path / "activity.json", raising=False)
    except Exception:
        pass
    try:
        import modules.sleep_state as s
        monkeypatch.setattr(s, "FILE", tmp_path / "sleep.json", raising=False)
    except Exception:
        pass
