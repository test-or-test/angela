# -*- coding: utf-8 -*-
"""Публичный тест: стабильное ядро идёт первым, бюджет работает."""
from modules.context_manager import ContextManager, BlockKind


def test_static_core_goes_first():
    cm = ContextManager(user_id=1, num_ctx=4096, num_predict=256, safety_margin=128)
    cm.add("core", BlockKind.STATIC, "ядро", priority=100)
    cm.add("recent", BlockKind.DYNAMIC, "хвост", priority=50, volatility=90)
    messages, meta = cm.assemble()
    text = "\n".join(m["content"] for m in messages if m["role"] == "system")
    assert text.index("ядро") < text.index("хвост")
    assert "tokens_in" in meta


def test_budget_drops_low_priority():
    cm = ContextManager(user_id=1, num_ctx=1200, num_predict=100, safety_margin=100)
    cm.add("core", BlockKind.STATIC, "ядро " * 20, priority=100)
    cm.add("huge", BlockKind.DYNAMIC, "мусор " * 2000, priority=1, volatility=90)
    _, meta = cm.assemble()
    assert meta.get("dropped"), "низкоприоритетный блок должен быть выброшен"
