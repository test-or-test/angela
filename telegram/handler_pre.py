# -*- coding: utf-8 -*-
"""Приём входящего: прочитано, текст, uid, сон, досье, ссылка, вопросы.

Вынесено из `telegram/handler_text.py` (06.12.2026). Возвращает
`(text, user_id)` или `None`, если сообщение пустое после чистки.

`strip_env_details` берётся у handler_text лениво.
"""
import asyncio
import logging
import re

log = logging.getLogger("handler_pre")


def _h():
    from telegram import handler_text
    return handler_text




async def prepare_incoming(event, text_override):
    # Reset boredom timer when user sends any message
    # This prevents duplicate/nighttime spam since last_activity resets
    try:
        from telegram.client import _boredom_manager
        if _boredom_manager:
            _boredom_manager.reset_timer()
            log.debug("Boredom timer reset by incoming message")
    except Exception:
        pass

    # 🔴 Отмечаем прочитанным СРАЗУ, как только взялись за сообщение.
    # Владелец (11.10.2026): «в телеге, когда отправляешь сообщение — одна галочка,
    # когда прочитал — две; режет глаз, что галочки не меняются на две, когда модель
    # увидела сообщение». Раньше `read_acknowledge` вызывался ТОЛЬКО для не-создателя
    # и лишь ПОСЛЕ отправки ответа — поэтому у владельца галочки не менялись вовсе.
    try:
        await event.client.send_read_acknowledge(event.chat_id)
    except Exception as e:
        log.debug("отметить прочитанным не вышло: %s", e)

    text = (text_override if text_override is not None
            else (event.message.text or "")).strip()
    # Strip Kilo/IDE-injected <environment_details> blocks and any markup
    # that may arrive glued to the real message text.
    try:
        text = _h().strip_env_details(text)
    except Exception:
        pass
    text = text.strip()
    if not text:
        return

    # 🔴 uid нужен сну и досье НИЖЕ. Раньше он присваивался после них, оба вызова
    # падали NameError (и глушились `except: pass`) — сон не будился, досье не
    # пополнялось. Найдено ревью 06.12.2026.
    user_id = event.sender_id

    # Сон: первый, кто написал в окне 23:00–10:00, будит её.
    try:
        from modules.sleep_state import note_message as _note_sleep
        _note_sleep(user_id)
    except Exception:
        pass

    # Досье: только прямые слова («я люблю…», «я боюсь…»), без домыслов.
    try:
        from modules.dossier_extract import observe as _observe_dossier
        _observe_dossier(user_id, text)
    except Exception:
        pass

    # Ссылка в сообщении: сначала читаем тело страницы, а не отвечаем по
    # заголовку/превью. Текст кладём в контекст этого хода.
    try:
        _urls = re.findall(r"https?://[^\s<>\"]+", text)
        if _urls and not text.lower().startswith(("/", "!")):
            from modules.read_url import read_url
            _page = await asyncio.to_thread(read_url, _urls[0])
            if _page.get("ok") and _page.get("text"):
                text = (text + "\n\n[ТЕКСТ ПО ССЫЛКЕ]\n" +
                        _page["text"][:6000] + "\n[/ТЕКСТ ПО ССЫЛКЕ]")
    except Exception as _ue:
        log.debug("чтение ссылки не удалось: %s", _ue)

    # Он ответил — все её неотвеченные вопросы к нему закрыты. Догон не нужен.
    try:
        from telegram.social_grudge import mark_user_answered
        mark_user_answered(event.sender_id)
        from modules.contact_state import note_user_message
        note_user_message(event.sender_id)
        from modules.rumination import resolve as _resolve_rumination
        _resolve_rumination(event.sender_id)
    except Exception:
        pass
    return text, user_id
