# -*- coding: utf-8 -*-
"""Публичный тест: право не знать включается на вопросы о себе."""
from modules.not_knowing import context


def test_context_triggers_on_self_question():
    assert context("как ты это делаешь?")
    assert context("что у тебя в голове?")


def test_context_silent_on_plain_message():
    assert context("привет, как дела") == ""
    assert context("что нового в мире") == ""
