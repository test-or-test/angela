# -*- coding: utf-8 -*-
"""Публичный тест финала ответа: чистка, доставка, пост-обработка."""
import asyncio
import sys
import types

import telegram.handler_finish as hf


class FakeH:
    @staticmethod
    async def _resolve_word_request(uid, name, text, response):
        return response + "!"

    @staticmethod
    def trace(*a, **k):
        return None

    @staticmethod
    def select_burn(profile):
        return ""

    @staticmethod
    def strip_env_details(text):
        return text


class Event:
    pass


def test_finish_delivers(monkeypatch):
    calls = {}
    fake_diary = types.ModuleType("telegram.handler_diary")
    fake_diary.save_elective_diary = lambda clean, uid: clean
    fake_relay = types.ModuleType("telegram.handler_relay")
    async def _relay(*a, **k):
        return False
    fake_relay.handle_relay_marker = _relay
    fake_delivery = types.ModuleType("telegram.handler_delivery")
    async def _deliver(event, **k):
        calls["clean"] = k.get("clean")
        return True
    fake_delivery.deliver_answer = _deliver
    fake_after = types.ModuleType("telegram.handler_after")
    async def _after(*a, **k):
        return None
    fake_after.after_response = _after
    for name, mod in (
        ("telegram.handler_diary", fake_diary),
        ("telegram.handler_relay", fake_relay),
        ("telegram.handler_delivery", fake_delivery),
        ("telegram.handler_after", fake_after),
    ):
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(hf, "_h", lambda: FakeH)

    asyncio.run(hf.finish_response(
        Event(), user_id=1, name="Тест", text="привет",
        response="ответ", profile={}, is_service=False,
    ))
    assert calls["clean"] == "ответ!"
