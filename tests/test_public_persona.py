# -*- coding: utf-8 -*-
from angela_public.persona import list_personas, load, system_with_examples


def test_list_personas_contains_default_and_blank():
    names = list_personas()
    assert "default" in names
    assert "blank" in names


def test_examples_are_in_system_prompt():
    p = load("default")
    assert p.name
    text = system_with_examples("default")
    assert "ПРИМЕРЫ ГОЛОСА" in text
    assert p.examples
