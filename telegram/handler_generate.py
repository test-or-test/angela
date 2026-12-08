# -*- coding: utf-8 -*-
"""Генерация ответа: shadow, сцена, обращение, тон жизни, вызов модели.

Вынесено из `telegram/handler_text.py` (06.12.2026). Возвращает
`(response, is_service)`; `is_service` — служебный ответ, его нельзя
сохранять как её реплику.
"""
import asyncio
import logging

log = logging.getLogger("handler_generate")


def _h():
    from telegram import handler_text
    return handler_text




async def generate_reply(event, *, user_id, name, text, record_user_message):
    # 🔴 SHADOW (15.11.2026): считаем внутреннее состояние и пишем в
    # memory/life/shadow_packets.jsonl, но НЕ подмешиваем его в промпт.
    # Отдельный поток, чтобы файловый ввод-вывод не задерживал ответ.
    from telegram.handler_helpers import _observe_shadow
    from telegram.responses import generate_response as _generate_response
    _observe_shadow(user_id, text)

    # Рамка сцены: 2B только наблюдает, в текущий ответ НЕ влияет.
    _scene_note = ""
    try:
        from modules.scene_stream import schedule as _scene_schedule
        try:
            from telegram.client import chat_histories as _chat_hist
            _hist = list((_chat_hist or {}).get(str(user_id), []))
        except Exception:
            _hist = []
        _scene_schedule(user_id, _hist + [{"role": "user", "content": text}])
    except Exception as e:
        log.debug("scene stream failed: %s", e)

    # 2B-монитор обращений: «рыбка» и прочее, чего нет в коротком списке.
    _address_note = ""
    try:
        from modules.address_terms import find_terms, has_name, context_term
        from modules.nickname_memory import observe as _nick_observe
        for _known in find_terms(text):
            _nick_observe(user_id, _known, "to_her")
        if not find_terms(text) and not has_name(text):
            from modules.address_monitor import detect as _detect_address
            _term = await asyncio.to_thread(_detect_address, text)
            if _term:
                try:
                    _intim = int(_h().get_mood_instance().get_user_intimacy(user_id))
                except Exception:
                    _intim = None
                _address_note = context_term(user_id, _term, _intim)
                _nick_observe(user_id, _term, "to_her")
                log.info("Обращение: %s", _term)
    except Exception as e:
        log.debug("address monitor failed: %s", e)

    # Решение по состоянию: reply / wait. Не рубит ответ, а задаёт тон.
    _life_note = ""
    try:
        from modules.life_shadow import choose_live_action
        from modules.sleep_state import debt as _sleep_debt
        _life_action = choose_live_action(
            ["reply", "wait"],
            {"he_wrote": True, "sleep_debt": _sleep_debt()},
        )
        log.info("Игра/жизнь: действие в чате=%s (sleep_debt=%.2f)",
                 _life_action, _sleep_debt())
        if _life_action == "wait":
            _life_note = ("Ты вымотана/не в ресурсе: ответь коротко, без инициативы "
                          "и без длинных рассуждений. Не игнорируй его.")
    except Exception as e:
        log.debug("life chat action failed: %s", e)

    async with _h().typing_indicator(event):
        try:
            from modules.nickname_memory import prompt_block as _nick_block
            _nick_note = _nick_block(user_id)
        except Exception:
            _nick_note = ""
        _notes = "\n".join(x for x in (_life_note, _scene_note, _address_note, _nick_note) if x)
        response = await _generate_response(user_id, name, text,
                                           extra_note=_notes,
                                           record_user_message=record_user_message)
    return response, _h().is_service_reply(response)
