# -*- coding: utf-8 -*-
"""Гейты доступа: пауза бота и приватность создателя.

Вынесено из `telegram/handler_text.py` (06.12.2026). Пауза отвечает всем,
кроме создателя. Чужим нельзя рассказывать о создателе и их личном.

`True` — ответ уже отправлен, обработчику нужно выйти.
"""
import logging
import os
import re
from types import SimpleNamespace

try:
    from telegram import client as _c
except Exception:
    _c = SimpleNamespace(paused=False)

try:
    from telegram.config import CREATOR_ID
except Exception:
    CREATOR_ID = int(os.getenv("CREATOR_ID", "0"))

log = logging.getLogger("handler_gate")




async def should_stop_for_pause(event, user_id) -> bool:
    # Check pause
    try:
        from modules.runtime_flags import is_paused as _is_paused
        _paused = _is_paused() or getattr(_c, "paused", False)
    except Exception:
        _paused = getattr(_c, "paused", False)
    if _paused and user_id != CREATOR_ID:
        await event.respond(
            "\U0001f634 \u042f \u0441\u0435\u0439\u0447\u0430\u0441 "
            "\u043d\u0430 \u043f\u0430\u0443\u0437\u0435. "
            "\u041f\u043e\u0434\u043e\u0436\u0434\u0438 \u043d\u0435\u043c\u043d\u043e\u0433\u043e."
        )
        return True
    return False


async def blocks_creator_privacy(event, lower: str) -> bool:
    _creator_claim = (
        'создатель', 'creator', 'хозяин', 'твой создатель',
        'с кем ты общаешься', 'твои пользователи', 'кто тебе пишет',
        'твои разговоры', 'что он говорит', 'что он пишет',
        'ты с ним', 'ваши разговоры', 'он тебе',
    )
    _about_creator = any(k in lower for k in _creator_claim)
    # В приватной версии здесь дополнительная проверка имени создателя.
    # В публичной её нет: имён и личных привязок в коде быть не должно.
    if _about_creator:
        await event.respond("Это личное.")
        return True
    return False



async def blocked_by_rate_limit(event, user_id, name) -> bool:
    """Слишком много команд — предупредить и выйти."""
    from modules.rate_limiter import check_command_rate_limit
    allowed, info = await check_command_rate_limit(user_id)
    if allowed:
        return False
    retry_after = info.get("retry_after", 60)
    if info.get("blocked"):
        msg = f"\u23f3 \u041f\u043e\u0434\u043e\u0436\u0434\u0438 \u043d\u0435\u043c\u043d\u043e\u0433\u043e, {name}! \u0421\u043b\u0438\u0448\u043a\u043e\u043c \u043c\u043d\u043e\u0433\u043e \u043a\u043e\u043c\u0430\u043d\u0434. \u041f\u043e\u043f\u0440\u043e\u0431\u0443\u0439 \u0447\u0435\u0440\u0435\u0437 {retry_after} \u0441\u0435\u043a."
    else:
        msg = f"\u23f3 \u0421\u043b\u0438\u0448\u043a\u043e\u043c \u043c\u043d\u043e\u0433\u043e \u043a\u043e\u043c\u0430\u043d\u0434, {name}. \u041f\u043e\u0434\u043e\u0436\u0434\u0438 {retry_after} \u0441\u0435\u043a."
    try:
        from telegram.client import client
        await client.send_message(user_id, msg)
    except Exception:
        pass
    return True


async def game_away(event, user_id, text) -> bool:
    """Пока она играет — реплика идёт в очередь игры, без ответа персоны."""
    try:
        from telegram.game_play import is_playing as _gp_playing
        if _gp_playing() and not re.search(
                r"(\u043f\u043e\u0438\u0433\u0440\u0430\u0439|\u0438\u0433\u0440\u0430\u0439|\u0445\u0432\u0430\u0442\u0438\u0442\s+\u0438\u0433\u0440\u0430\u0442\u044c|\u0437\u0430\u043a\u0440\u043e\u0439\s+\u0438\u0433\u0440\u0443|\u0437\u0430\u043a\u043e\u043d\u0447\u0438\s+\u0438\u0433\u0440\u0443|\u0441\u0442\u043e\u043f)", text, re.I):
            from modules.game_away import queue as _gq, away_reply as _gar
            _gq(user_id, text)
            await event.respond(_gar())
            return True
    except Exception as e:
        log.debug("game away gate: %s", e)
    return False
