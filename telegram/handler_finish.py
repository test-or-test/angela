# -*- coding: utf-8 -*-
"""Финал ответа: слово-словарь, burn, дневник, relay, доставка, пост-обработка.

Вынесено из `telegram/handler_text.py` (06.12.2026). Вызывается только когда
ответ непустой.
"""
import asyncio
import logging
import os

try:
    from telegram.config import CREATOR_ID
except Exception:
    CREATOR_ID = int(os.getenv("CREATOR_ID", "0"))

log = logging.getLogger("handler_finish")


def _h():
    from telegram import handler_text
    return handler_text




async def finish_response(event, *, user_id, name, text, response, profile, is_service):
    # Её просьба о значении слова: [СЛОВО: шнырь] → словарь → ответ заново
    # (2026-10-07). Маркер вырезается и в чат не уходит.
    response = await _h()._resolve_word_request(user_id, name, text, response)
    try:
        from modules.nickname_memory import observe_her_async
        asyncio.create_task(observe_her_async(user_id, response))
    except Exception:
        pass
    _h().trace("decide", "response", user_id, "reply generated",
          why="incoming msg", result="%d chars" % len(response))
    # Add burn to response if available (only for non-creator)
    if user_id != CREATOR_ID:
        try:
            burn_text = _h().select_burn(profile)
            if burn_text:
                response = response + "\n\n" + burn_text
        except Exception:
            pass

    # Extract sticker markers from response
    clean = _h().strip_env_details(response)

    from telegram.handler_diary import save_elective_diary
    clean = save_elective_diary(clean, user_id)

    from telegram.handler_relay import handle_relay_marker
    if await handle_relay_marker(event, user_id, clean):
        return

    from telegram.handler_delivery import deliver_answer
    if not await deliver_answer(
        event, user_id=user_id, name=name, text=text,
        clean=clean, is_service=is_service,
    ):
        return

    from telegram.handler_after import after_response
    await after_response(event, user_id=user_id, name=name, text=text,
                         response=response, profile=profile)
