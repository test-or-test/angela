# -*- coding: utf-8 -*-
from angela_public.facts import block, extract


def test_extract_name_likes_work():
    facts = extract("Меня зовут Алекс. Я люблю панк. Я работаю в офисе.")
    assert facts["name"] == "Алекс"
    assert "панк" in facts["likes"]
    assert "офисе" in facts["works"]


def test_explicit_remember():
    assert extract("Запомни: не люблю утренние звонки")["note"].startswith("не люблю")


def test_block_is_honest():
    text = block([{"key": "name", "value": "Алекс"}])
    assert "НЕДОВЕРЕННЫЕ" in text
