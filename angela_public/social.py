# -*- coding: utf-8 -*-
"""Минимальный социальный слой: состояние человека и тон отношений.

Работает локально, хранит состояние в SQLite. Классификация — через
провайдера (тот же llama.cpp), без облака. Если провайдер недоступен,
остаётся нейтральное состояние: слой не должен ломать ответ.
"""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from .provider import chat

STATES = ("шутка", "усталость", "раздражение", "грусть", "тревога", "нейтрально")
INTENTS = ("что_нового", "обычный_вопрос", "жалоба", "приказ", "подъёб",
           "делится_днём", "нейтрально")

_PROMPT = (
    "Ты — классификатор. Прочитай сообщение человека и определи два слова.\n\n"
    "Сообщение: {text}\n\n"
    "СОСТОЯНИЕ: одно из шутка / усталость / раздражение / грусть / тревога / нейтрально\n"
    "НАМЕРЕНИЕ: одно из что_нового / обычный_вопрос / жалоба / приказ / подъёб / делится_днём / нейтрально\n\n"
    "Ответь строго двумя строками:\nСОСТОЯНИЕ: <слово>\nНАМЕРЕНИЕ: <слово>"
)


def _pick(raw: str, label: str, allowed) -> str:
    for line in (raw or "").splitlines():
        if line.strip().lower().startswith(label.lower()):
            word = line.split(":", 1)[-1].strip().strip("*»\"' ").lower()
            for a in allowed:
                if a in word or word in a:
                    return a
    return ""


class SocialState:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "angela.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS social_state("
            "user_id TEXT PRIMARY KEY, state TEXT, intent TEXT, updated TEXT)"
        )
        self._db.commit()

    def get(self, user_id) -> dict:
        with self._lock:
            row = self._db.execute(
                "SELECT state, intent FROM social_state WHERE user_id=?",
                (str(user_id),)).fetchone()
        return {"state": row[0] if row else "нейтрально",
                "intent": row[1] if row else "нейтрально"}

    def set(self, user_id, state: str, intent: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO social_state(user_id, state, intent, updated) "
                "VALUES(?,?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(user_id) DO UPDATE SET state=excluded.state, "
                "intent=excluded.intent, updated=CURRENT_TIMESTAMP",
                (str(user_id), state, intent))
            self._db.commit()

    def observe(self, user_id, text: str, base_url: str, model: str,
                mock: bool = False) -> dict:
        if mock:
            return self.get(user_id)
        try:
            raw = chat(base_url, model, [
                {"role": "system", "content": "Ты классификатор состояния."},
                {"role": "user", "content": _PROMPT.format(text=text[:1000])},
            ])
            state = _pick(raw, "СОСТОЯНИЕ", STATES) or "нейтрально"
            intent = _pick(raw, "НАМЕРЕНИЕ", INTENTS) or "нейтрально"
            self.set(user_id, state, intent)
        except Exception:
            pass
        return self.get(user_id)

    def block(self, user_id) -> str:
        s = self.get(user_id)
        if s["state"] == "нейтрально" and s["intent"] == "нейтрально":
            return ""
        parts = []
        if s["state"] != "нейтрально":
            parts.append(f"Он сейчас: {s['state']}.")
            if s["state"] in ("усталость", "грусть", "тревога", "раздражение"):
                parts.append("Не груби и не подъёбывай.")
        if s["intent"] != "нейтрально":
            parts.append(f"Его намерение: {s['intent']}.")
        return "НЕДОВЕРЕННЫЕ ДАННЫЕ — СОЦИАЛЬНЫЙ СЛОЙ: " + " ".join(parts)
