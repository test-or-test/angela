# -*- coding: utf-8 -*-
"""Публичный тест математики куба."""
from telegram.mood_cube import MoodCube, clamp


def test_clamp():
    assert clamp(120) == 100
    assert clamp(-120) == -100
    assert clamp(50, 0, 100) == 50


def test_user_cube_and_bleed():
    c = MoodCube()
    c.set(1, "intimacy", 50)
    assert c.user(1)["intimacy"] == 50
    c.shift(1, "valence", 0.4, bleed=0.5)
    c.shift(1, "valence", 0.4, bleed=0.5)
    assert c.user(1)["valence"] > 0
    assert c.global_cube["valence"] > 0
