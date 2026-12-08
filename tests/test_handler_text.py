# -*- coding: utf-8 -*-
"""Публичный тест: поток проходит шаги и не тащит личные ветки."""
import asyncio
import sys
import types

import telegram.handler_text as ht


def test_flow_calls_generate_and_finish(monkeypatch):
    calls = []
    fake_pre = types.ModuleType("telegram.handler_pre")
    async def _prep(event, override):
        return "привет", 1
    fake_pre.prepare_incoming = _prep

    fake_gate = types.ModuleType("telegram.handler_gate")
    async def _no(*a, **k):
        return False
    fake_gate.should_stop_for_pause = _no
    fake_gate.blocks_creator_privacy = _no
    fake_gate.blocked_by_rate_limit = _no
    fake_gate.game_away = _no

    fake_gen = types.ModuleType("telegram.handler_generate")
    async def _gen(*a, **k):
        calls.append("generate")
        return "ответ", False
    fake_gen.generate_reply = _gen

    fake_fin = types.ModuleType("telegram.handler_finish")
    async def _fin(*a, **k):
        calls.append("finish")
    fake_fin.finish_response = _fin

    for name, mod in (
        ("telegram.handler_pre", fake_pre),
        ("telegram.handler_gate", fake_gate),
        ("telegram.handler_generate", fake_gen),
        ("telegram.handler_finish", fake_fin),
    ):
        monkeypatch.setitem(sys.modules, name, mod)

    asyncio.run(ht.handle_text_message(object()))
    assert calls == ["generate", "finish"]
