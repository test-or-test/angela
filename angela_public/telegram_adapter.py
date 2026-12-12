# -*- coding: utf-8 -*-
"""Минимальный Telegram-адаптер через Bot API. Без Telethon."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from .server import ChatApp

API = "https://api.telegram.org/bot{token}/{method}"


class TelegramBot:
    def __init__(self, token: str, app: ChatApp, allow: set[int] | None = None,
                 timeout: int = 35):
        if not token:
            raise ValueError("telegram token is empty")
        self.token = token
        self.app = app
        self.allow = allow or set()
        self.timeout = timeout
        self.offset = 0

    def call(self, method: str, payload: dict) -> dict:
        req = urllib.request.Request(
            API.format(token=self.token, method=method),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def send(self, chat_id: int, text: str) -> None:
        for i in range(0, len(text), 4000):
            self.call("sendMessage", {"chat_id": chat_id,
                                      "text": text[i:i + 4000]})

    def handle(self, update: dict) -> str | None:
        msg = update.get("message") or {}
        text = (msg.get("text") or "").strip()
        chat = (msg.get("chat") or {}).get("id")
        user = (msg.get("from") or {}).get("id")
        if not text or not chat:
            return None
        if self.allow and user not in self.allow:
            self.send(chat, "Это приватный экземпляр. Доступ закрыт.")
            return None
        answer = self.app.answer(text, user_id=str(user or chat))
        self.send(chat, answer)
        return answer

    def poll_once(self) -> int:
        data = self.call("getUpdates", {
            "offset": self.offset, "timeout": 20,
            "allowed_updates": ["message"],
        })
        count = 0
        for upd in data.get("result") or []:
            self.offset = max(self.offset, int(upd.get("update_id", 0)) + 1)
            self.handle(upd)
            count += 1
        return count

    def run(self) -> None:
        print("telegram adapter: polling")
        while True:
            try:
                self.poll_once()
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"telegram: {e}; retry")
                time.sleep(3)
            except KeyboardInterrupt:
                return
