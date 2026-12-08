# -*- coding: utf-8 -*-
"""Публичный тест: три повтора поднимают прозвище, настроение фильтрует."""
import sys
import types

import pytest

from modules import nickname_memory as nm


@pytest.fixture
def store(monkeypatch, tmp_path):
    profiles = {}
    fake = types.ModuleType("modules.user_profile")

    def _profile(uid):
        return profiles.setdefault(int(uid), {
            "how_calls_angela": [], "how_angela_calls_him": [],
        })

    fake.load_profile = _profile

    def _his(uid, term):
        vals = _profile(uid)["how_calls_angela"]
        if term not in vals:
            vals.append(term)
        return True

    def _her(uid, term):
        vals = _profile(uid)["how_angela_calls_him"]
        if term not in vals:
            vals.append(term)
        return True

    fake.remember_how_she_calls_him = _his
    fake.remember_her_nickname = _her
    monkeypatch.setitem(sys.modules, "modules.user_profile", fake)
    monkeypatch.setattr(nm, "FILE", tmp_path / "nicknames.json", raising=False)
    return profiles


def test_three_repeats_promote(store):
    for _ in range(3):
        nm.observe(1, "капитан", "to_her")
        nm.observe(1, "усталое животное", "to_him")
    assert "капитан" in store[1]["how_calls_angela"]
    assert "усталое животное" in store[1]["how_angela_calls_him"]


def test_mood_filter(store):
    for _ in range(3):
        nm.observe(1, "солнце", "to_him", {"valence": 90, "arousal": 50, "dominance": 50})
        nm.observe(1, "зануда", "to_him", {"valence": 5, "arousal": 60, "dominance": 70})
    good = nm.prompt_block(1, {"valence": 90, "arousal": 50, "dominance": 50})
    bad = nm.prompt_block(1, {"valence": 5, "arousal": 60, "dominance": 70})
    assert "солнце" in good and "зануда" not in good
    assert "зануда" in bad and "солнце" not in bad
