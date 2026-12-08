# -*- coding: utf-8 -*-
"""Публичный тест гигиены памяти: мусор и ключ дедупа."""
from modules.memory_filters import fact_dedup_key, is_junk_fact


def test_dedup_key_strips_role():
    assert fact_dedup_key("Анжела любит кофе") == fact_dedup_key("Он любит кофе")


def test_junk_fact_rejects_headers_and_negations():
    assert is_junk_fact("Вот всё конкретное, что можно извлечь:")
    assert is_junk_fact("нет новых фактов")
    assert is_junk_fact("ты любишь кофе?")
    assert not is_junk_fact("любит кофе по утрам")
