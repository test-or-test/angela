# -*- coding: utf-8 -*-
"""Публичный тест генерации: поток собирает notes и зовёт модель."""
import asyncio
import sys
import types
from contextlib import asynccontextmanager

import telegram.handler_generate as hg


class FakeH:
    @staticmethod
    @asynccontextmanager
    async def typing_indicator(event):
        yield

    @staticmethod
    def is_service_reply(text):
        return False


def test_generate_reply_calls_model(monkeypatch):
    fake_h = types.ModuleType("telegram.handler_text")
    fake_h.typing_indicator = FakeH.typing_indicator
    fake_h.is_service_reply = FakeH.is_service_reply
    fake_resp = types.ModuleType("telegram.responses")

    async def _gen(*a, **k):
        return "ответ"

    fake_resp.generate_response = _gen
    monkeypatch.setitem(sys.modules, "telegram.handler_text", fake_h)
    monkeypatch.setitem(sys.modules, "telegram.responses", fake_resp)

    async def run():
        return await hg.generate_reply(
            object(), user_id=1, name="Тест", text="привет", record_user_message=False
        )

    response, service = asyncio.run(run())
    assert response == "ответ"
    assert service is False
