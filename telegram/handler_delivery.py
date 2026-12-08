# -*- coding: utf-8 -*-
"""Публичная доставка: отправить готовый текст."""
from __future__ import annotations


async def deliver_answer(event, *, user_id, name, text, clean, is_service=False):
    if not clean:
        return False
    try:
        await event.respond(clean)
        return True
    except Exception:
        return False
