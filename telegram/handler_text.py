# -*- coding: utf-8 -*-
"""Публичный поток текстового хода.

Это очищенная схема, а не полная копия приватного `handler_text`. Личные
ветки, обращения и сценарии остаются в локальной версии; здесь только порядок
шагов и точки расширения.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

log = logging.getLogger("handler_text")


@asynccontextmanager
async def typing_indicator(event):
    """Публичная заглушка: в полном рантайме здесь «печатает…»."""
    yield


class _MoodStub:
    def get_user_intimacy(self, user_id):
        return 50


def get_mood_instance():
    return _MoodStub()


def is_service_reply(text: str) -> bool:
    return False


async def _resolve_word_request(user_id, name, text, response):
    return response


def trace(*args, **kwargs):
    return None


def select_burn(profile):
    return ""


def strip_env_details(text: str) -> str:
    return text


async def handle_text_message(event, text_override=None, record_user_message=True):
    """Приём → гейты → команды → генерация → финал.

    В приватной версии между этими шагами живут:
    - проверка создателя и личных обращений;
    - игровые команды и сценарии;
    - burn/дневник/relay;
    - личные ветки ответа.
    В публичной они вынесены в отдельные модули или заменены заглушками.
    """
    from telegram.handler_pre import prepare_incoming
    prepared = await prepare_incoming(event, text_override)
    if prepared is None:
        return
    text, user_id = prepared

    from telegram.handler_gate import (
        should_stop_for_pause,
        blocks_creator_privacy,
        blocked_by_rate_limit,
        game_away,
    )
    if await should_stop_for_pause(event, user_id):
        return
    if await blocks_creator_privacy(event, text.lower()):
        return
    if await blocked_by_rate_limit(event, user_id, "гость"):
        return
    if await game_away(event, user_id, text):
        return

    # Команды и игра в приватной версии подключаются здесь.
    from telegram.handler_generate import generate_reply
    response, is_service = await generate_reply(
        event, user_id=user_id, name="гость", text=text,
        record_user_message=record_user_message,
    )
    if not response:
        return

    from telegram.handler_finish import finish_response
    await finish_response(
        event, user_id=user_id, name="гость", text=text,
        response=response, profile={}, is_service=is_service,
    )
