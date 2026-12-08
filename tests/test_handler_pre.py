# -*- coding: utf-8 -*-
"""Публичный тест приёма входящего: текст, uid, пустое сообщение."""
import asyncio

from telegram.handler_pre import prepare_incoming


class Msg:
    text = "привет"


class Client:
    async def send_read_acknowledge(self, chat_id):
        return None


class Event:
    chat_id = 1
    sender_id = 42
    message = Msg()
    client = Client()


def test_prepare_incoming_returns_text_and_uid():
    text, uid = asyncio.run(prepare_incoming(Event(), None))
    assert text == "привет"
    assert uid == 42


def test_prepare_incoming_skips_empty():
    ev = Event()
    ev.message = Msg()
    ev.message.text = "   "
    assert asyncio.run(prepare_incoming(ev, None)) is None
