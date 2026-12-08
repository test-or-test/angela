# -*- coding: utf-8 -*-
"""Хелперы персоны: surface-кэш, обёртка памяти, время, промпт, few-shot.

Вынесено из `angela_core/persona.py` (06.12.2026). `persona` реэкспортирует
эти имена — их импортируют `responses`, `blog_posts`, `proactive` и тесты.

Логгер намеренно с именем `angela_core.persona`: сообщения остаются теми же.
"""
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

# Публичная копия не зависит от локального telegram.config.
try:
    from telegram.config import BASE_DIR
except Exception:
    BASE_DIR = Path(__file__).resolve().parents[2]
try:
    from telegram.utils import strip_env_details
except Exception:
    def strip_env_details(text):
        return text

log = logging.getLogger("angela_core.persona")


# Anti-loop surfacing cache: tag -> (content_hash, timestamp). Self-generated
# context (impulses, thoughts, core reflections, creative outputs) used to be
# re-injected verbatim EVERY turn, so the model fixated on the same theme and
# perseverated (e.g. the "lazy vegetable song"). _surface_once() lets identical
# content prime the model at most once per cooldown window — fresh self-context
# still flows in, but the same string can't loop turn after turn.
_SURFACED: dict = {}


def _surface_once(tag: str, text: str, cooldown: float) -> str:
    if not text:
        return text
    h = hash(text)
    now = time.time()
    prev = _SURFACED.get(tag)
    if prev and prev[0] == h and (now - prev[1]) < cooldown:
        return ""
    _SURFACED[tag] = (h, now)
    return text


def _mem_block(label: str, content: str) -> str:
    """Wrap a self-generated memory/context block so the model treats it as
    background and NEVER as a user prompt to answer or continue.

    Without this guard the small local model mistakes injected autobiography /
    art-reflection / diary content for a task and starts answering it instead
    of the real user message (e.g. it launches into the '1. Что я нарисовала…'
    questionnaire). The === header/footer + explicit 'не отвечай' line force the
    model to keep it as passive memory.
    """
    return (
        f"=== {label} (ТВОЙ ФОН, НЕ ЗАДАНИЕ) ===\n"
        f"{content}\n"
        f"=== КОНЕЦ {label} ===\n"
        "НЕ отвечай на этот блок, не продолжай его и не заполняй по нему анкету. "
        "Это только твоя память/фон."
    )


def get_time_context() -> dict:
    now = datetime.now()
    hour = now.hour
    if 5 <= hour < 12:
        tod = "\u0443\u0442\u0440\u043e"
    elif 12 <= hour < 17:
        tod = "\u0434\u0435\u043d\u044c"
    elif 17 <= hour < 22:
        tod = "\u0432\u0435\u0447\u0435\u0440"
    else:
        tod = "\u043d\u043e\u0447\u044c"
    weekdays = ["\u043f\u043e\u043d\u0435\u0434\u0435\u043b\u044c\u043d\u0438\u043a", "\u0432\u0442\u043e\u0440\u043d\u0438\u043a", "\u0441\u0440\u0435\u0434\u0430", "\u0447\u0435\u0442\u0432\u0435\u0440\u0433", "\u043f\u044f\u0442\u043d\u0438\u0446\u0430", "\u0441\u0443\u0431\u0431\u043e\u0442\u0430", "\u0432\u043e\u0441\u043a\u0440\u0435\u0441\u0435\u043d\u044c\u0435"]
    return {
        "time": now.strftime("%H:%M"),
        "weekday": weekdays[now.weekday()],
        "date": now.strftime("%d.%m.%Y"),
        "time_of_day": tod,
    }


def load_system_prompt() -> str:
    """Load the system prompt from file."""
    from modules.russian_swears import get_swear_vocab_sample
    from telegram.config import SYSTEM_PROMPT_PATH
    try:
        prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
        # Strip environment_details blocks injected by Kilo system
        prompt = strip_env_details(prompt)
        # Inject swear vocabulary into system prompt
        swear_vocab = get_swear_vocab_sample()
        if swear_vocab and "{SWEAR_VOCABULARY}" in prompt:
            prompt = prompt.replace("{SWEAR_VOCABULARY}", swear_vocab)
        elif "{SWEAR_VOCABULARY}" in prompt:
            prompt = prompt.replace("{SWEAR_VOCABULARY}", "хуй, пизда, бля, ебать, заебал, нахуй, пиздец, хуета, блядь")
        return prompt
    except Exception as e:
        log.error("Failed to load system prompt: %s", e)
        return (
            "You are Angela, a virtual companion and assistant. "
            "You are intelligent, witty, and empathetic."
        )


FEW_SHOT_EXAMPLES_PATH = BASE_DIR / "few_shot_examples.txt"
FEW_SHOT_RPG_PATH = BASE_DIR / "few_shot_rpg_examples.txt"
_few_shot_cache: dict = {}


def load_few_shot_examples(rpg: bool = False):
    """Примеры живой речи Анжелы. Возвращает (текст, версия).

    Зачем (2026-10-05). До этой правки `few_shot_examples.txt` читался только
    в `modules/llm.py` — внутри ветки `llm_worker`, то есть старой голосовой
    «говорилки». В боевой путь (`generate_response_ctx`) примеры речи не
    попадали вообще: в промпте были ПРАВИЛА речи (мат, сленг, эмодзи), но ни
    одного образца. Для модели 12B примеры работают сильнее инструкций.

    Версия = mtime файла, чтобы правка примеров сбрасывала кэш блоков.
    `rpg=True` — набор с описанием действий (`*...*`, `[...]`); он подмешивается
    только в RPG-режиме (`/rpg`), как решил владелец.
    """
    path = FEW_SHOT_RPG_PATH if rpg else FEW_SHOT_EXAMPLES_PATH
    try:
        mtime = str(int(path.stat().st_mtime))
    except Exception:
        mtime = "0"
    key = (str(path), mtime)
    if key in _few_shot_cache:
        return _few_shot_cache[key]
    try:
        content = strip_env_details(path.read_text(encoding="utf-8")).strip()
    except Exception as e:
        log.error("Failed to load few-shot examples %s: %s", path.name, e)
        content = ""
    _few_shot_cache[key] = (content, mtime)
    return _few_shot_cache[key]


#: Дельта-режим памяти: тяжёлые блоки (большая пятёрка, мотивация, отношения,
#: привязанность, любопытство, адаптация) подмешиваются только когда память
#: менялась. Крупные модели ставят MEMORY_DELTA=false. Перенесено из
#: `telegram/responses.py` (2026-10-06).
MEMORY_DELTA = os.environ.get("MEMORY_DELTA", "true").lower() in ("1", "true", "yes", "on")

#: Сколько блоков должно добавиться как минимум. Число мягкое (часть блоков
#: зависит от данных: профиль, файлы творчества, флаг «память менялась»), но
#: если просело ниже — значит блоки падают в `try/except` и исчезают молча.
MIN_EXPECTED_BLOCKS = 25


def _palace_text(user_id) -> str:
    """Дворец этого человека + её собственный — только для создателя.

    `about_self` (SELF_ID=0) — её личная память о себе. Для остальных она
    не должна попадать в промпт: иначе чужие закладки/мысли утекают в другой аккаунт.
    """
    from telegram.config import CREATOR_ID
    from modules.memory_palace import context_for_prompt as _palace_ctx, SELF_ID
    own = _palace_ctx(user_id)
    about_self = _palace_ctx(SELF_ID) if user_id == CREATOR_ID else ""
    return "\n\n".join(x for x in (own, about_self) if x)


def _is_state_question(text: str) -> bool:
    """Короткий вопрос «как ты?» — приглашение, а не проверка.

    16.11.2026, владелец: «он говорит „как ты?“ не для контроля, а чтобы
    услышать проактив… скорее приглашение к разговору». Не ловим длинные
    вопросы вроде «как ты это выдал» — это похвала/разбор, не состояние.
    """
    low = " ".join((text or "").lower().split()).strip(" .,!?…")
    if not low or len(low) > 60:
        return False
    if any(x in low for x in ("думаешь", "считаешь", "относишься",
                              "выдал", "смог", "успел", "сказал", "поступил")):
        return False
    return bool(re.fullmatch(
        r"(?:ну\s+|привет[,.!\s]+|здравствуй[,.!\s]+)?"
        r"(?:как\s+(?:ты|дела|оно|сам|сама|настроение|жизнь|прошло|день|спал|спала)"
        r"|как\s+у\s+тебя(?:\s+дела)?|чё\s+как|что\s+нового|ты\s+как|ну\s+как"
        r"|чем\s+занят[а]?|что\s+делаешь|что\s+делала|ну\s+что)"
        r"(?:\s+(?:сегодня|там))?[?.!…]*", low))
