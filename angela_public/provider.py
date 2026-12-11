# -*- coding: utf-8 -*-
"""Провайдер: OpenAI-совместимый /chat/completions без внешних зависимостей."""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class ProviderError(RuntimeError):
    pass


def chat(base_url: str, model: str, messages: list[dict], timeout: int = 180) -> str:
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
