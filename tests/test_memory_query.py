# -*- coding: utf-8 -*-
"""Публичный тест чистых частей памяти: FTS-запрос и распознавание темы."""
from modules.memory_query import _asks_about_past, _has_knowledge_query


def test_asks_about_past():
    assert _asks_about_past("а помнишь, что было вчера?")
    assert not _asks_about_past("привет, как дела")


def test_knowledge_query_detection():
    assert _has_knowledge_query("что такое упячка")
    assert _has_knowledge_query("кто такой шнырь")
    assert not _has_knowledge_query("привет как дела")
