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


def test_duplicate_tag_cannot_bypass_budget():
    cm = ContextManager(user_id=1, num_ctx=1200, num_predict=100, safety_margin=100)
    cm.add("core", BlockKind.STATIC, "ядро", priority=100)
    cm.add("dup", BlockKind.DYNAMIC, "маленький", priority=50, volatility=90)
    cm.add("dup", BlockKind.DYNAMIC, "огромный " * 2000, priority=1, volatility=90)
    messages, meta = cm.assemble()
    text = "\n".join(m["content"] for m in messages)
    assert "огромный" not in text
    assert meta.get("dropped")
