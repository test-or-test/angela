# -*- coding: utf-8 -*-
from angela_public.mood import Mood
from angela_public.store import SqliteMemory


def test_mood_roundtrip(tmp_path):
    m = SqliteMemory(tmp_path)
    mood = Mood.load(m)
    before = mood.snapshot()["valence"]
    mood.observe("люблю тебя, спасибо")
    after = Mood.load(m).snapshot()["valence"]
    assert after >= before


def test_mood_block_is_honest():
    m = SqliteMemory.__new__(SqliteMemory)
    class S:
        def get_state(self, k, default=None): return None
        def set_state(self, k, v): pass
    text = Mood.load(S()).block()
    assert "не факты о нём" in text
