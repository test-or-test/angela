# -*- coding: utf-8 -*-
"""Провайдер: OpenAI-совместимый /chat/completions без внешних зависимостей."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Iterator


class ProviderError(RuntimeError):
    pass


def mock_chat(messages: list[dict]) -> str:
    last = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            last = str(m.get("content") or "")
            break
    return (
        "Это mock-режим: модель не вызывается. "
        f"Я слышу: «{last[:200]}». "
        "Проверь память, факты и сборку промпта."
    )


def mock_stream(messages: list[dict]) -> Iterator[str]:
    text = mock_chat(messages)
    for word in text.split(" "):
        yield word + " "


def stream_chat(base_url: str, model: str, messages: list[dict],
                timeout: int = 180, mock: bool = False) -> Iterator[str]:
    """Потоковый ответ: SSE от OpenAI-совместимого сервера."""
    if mock:
        yield from mock_stream(messages)
        return
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.8,
        "max_tokens": 500,
        "stream": True,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    data = json.loads(payload)
                    delta = data["choices"][0].get("delta") or {}
                    piece = delta.get("content") or ""
                    if piece:
                        yield piece
                except Exception:
                    continue
    except urllib.error.URLError as e:
        raise ProviderError(f"provider unavailable: {e}") from e


def chat(base_url: str, model: str, messages: list[dict], timeout: int = 180,
         mock: bool = False) -> str:
    if mock:
        return mock_chat(messages)
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.8,
        "max_tokens": 500,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise ProviderError(f"provider unavailable: {e}") from e
    except Exception as e:
        raise ProviderError(f"provider error: {e}") from e
    try:
        return (data["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        raise ProviderError("malformed provider response") from e
