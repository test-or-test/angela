# -*- coding: utf-8 -*-
"""Публичный тест: обращение разрешается только после approve."""
from modules import address_terms as a


def test_unknown_term_pushes_back(monkeypatch, tmp_path):
    monkeypatch.setattr(a, "FILE", tmp_path / "terms.json", raising=False)
    ctx = a.context_term(1, "рыбка", 80)
    assert "НЕ договаривались" in ctx


def test_approved_term_allowed(monkeypatch, tmp_path):
    monkeypatch.setattr(a, "FILE", tmp_path / "terms.json", raising=False)
    a.approve(1, "рыбка", 40)
    ctx = a.context_term(1, "рыбка", 80)
    assert "разрешено" in ctx
