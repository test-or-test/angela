# -*- coding: utf-8 -*-
"""Публичные тесты сна и обратной связи тона."""
from angela_public.social_feedback import calibration_hint, outcome_kind
from modules import sleep_quality as sq


def test_outcome_kind_and_calibration():
    assert outcome_kind("шутка", "") == "зашло"
    assert outcome_kind("раздражение", "") == "задел"
    assert outcome_kind("нейтрально", "обычный_вопрос") == "мимо"
    assert "мягче" in calibration_hint(["задел", "задел", "мимо"])
    assert "заходили" in calibration_hint(["зашло", "зашло", "мимо"])
    assert calibration_hint(["задел", "зашло", "мимо"]) == ""


def test_social_outcomes_roundtrip(tmp_path):
    from angela_public.social import SocialState
    s = SocialState(tmp_path)
    s.record_outcome("u", "шутка", "")
    s.record_outcome("u", "раздражение", "")
    s.record_outcome("u", "раздражение", "")
    assert s.recent_outcomes("u") == ["зашло", "задел", "задел"]
    block = s.block("u")
    assert "НЕДОВЕРЕННЫЕ ДАННЫЕ" in block
    assert "задевал" in block or "мягче" in block


def test_sleep_quality():
    assert sq.sleep_quality(duration_h=8, woken=0, sleepless=False) == "good"
    assert sq.sleep_quality(duration_h=4, woken=0, sleepless=False) == "bad"
    assert sq.sleep_quality(duration_h=8, woken=0, sleepless=True) == "bad"
    assert sq.sleep_quality(duration_h=8, woken=0, sleepless=False,
                            dream_type="кошмар") == "bad"
    assert sq.morning_grievance("good", -50) == ("none", False)
    assert sq.morning_grievance("bad", -35)[1] is True
    assert sq.morning_mood_effect("bad")["valence"] < 0
