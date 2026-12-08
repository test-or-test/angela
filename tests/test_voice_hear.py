# -*- coding: utf-8 -*-
"""Публичный тест локального ASR-адаптера: чистка артефактов."""
from modules.voice_hear import clean_text


def test_clean_tail_noise():
    assert clean_text("привет, как дела й") == "привет, как дела"
    assert clean_text("й") == ""
    assert clean_text("нормальный текст") == "нормальный текст"
