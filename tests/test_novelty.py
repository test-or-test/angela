# -*- coding: utf-8 -*-
"""Публичный тест семантических дублей."""
from modules.novelty import similar, find_duplicate


def test_similar_stems():
    assert similar("панк культура мейнстрим сегодня", "панк культура мейнстрим сегодня")
    assert not similar("совсем другое содержание текста", "иная тема про кофе утром")


def test_find_duplicate():
    recent = ["почему панк стал мейнстримом", "кофе и утро"]
    assert find_duplicate("почему панк стал мейнстрим", recent)
    assert find_duplicate("совсем другая мысль", recent) is None
