# -*- coding: utf-8 -*-
"""Публичный тест гейтов: пауза и приватность."""
import asyncio

from telegram import handler_gate as g


class Event:
    def __init__(self):
        self.sent = []

    async def respond(self, text=None, **kwargs):
        self.sent.append(text)


def test_pause_blocks_non_creator(monkeypatch):
    monkeypatch.setattr(g._c, "paused", True, raising=False)
    ev = Event()
    assert asyncio.run(g.should_stop_for_pause(ev, 1)) is True
    assert ev.sent


def test_creator_privacy_blocks_creator_question():
    ev = Event()
    assert asyncio.run(g.blocks_creator_privacy(ev, "расскажи про создатель")) is True
    assert ev.sent == ["Это личное."]


def test_plain_message_is_not_blocked():
    ev = Event()
    assert asyncio.run(g.blocks_creator_privacy(ev, "привет, как дела")) is False
