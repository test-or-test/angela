# -*- coding: utf-8 -*-
from angela_public.config import Config
from angela_public.server import ChatApp
from angela_public.telegram_adapter import TelegramBot


def _bot(tmp_path, allow=None):
    app = ChatApp(Config("http://example/v1", "fake", "default", tmp_path, mock=True))
    bot = TelegramBot("test-token", app, allow=allow)
    sent = []
    bot.call = lambda method, payload: sent.append((method, payload)) or {"ok": True, "result": []}
    return bot, sent


def test_telegram_handle(tmp_path):
    bot, sent = _bot(tmp_path)
    answer = bot.handle({
        "message": {"text": "привет", "chat": {"id": 1}, "from": {"id": 42}}
    })
    assert answer and "mock" in answer.lower()
    assert sent and sent[0][0] == "sendMessage"


def test_telegram_allowlist(tmp_path):
    bot, sent = _bot(tmp_path, allow={99})
    assert bot.handle({
        "message": {"text": "привет", "chat": {"id": 1}, "from": {"id": 42}}
    }) is None
    assert "Доступ закрыт" in sent[0][1]["text"]
