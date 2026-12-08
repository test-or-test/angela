# -*- coding: utf-8 -*-
"""Чистые хелперы транспорта: маркеры, игра, слово, цели.

Вынесено из `telegram/handlers.py` (06.12.2026). Здесь нет ни клиента, ни
состояния: функции принимают текст/данные и возвращают результат. Поэтому их
можно проверять отдельно, а `handlers.py` остаётся роутером.

Почему это важно для логов: если «в чат утёк [DRAW]» или «слово не нашлось»,
искать надо в одном модуле, а не в 700-строчном фасаде.
"""
import asyncio
import logging
import re
from datetime import datetime

log = logging.getLogger("handler_helpers")


def _observe_shadow(user_id: int, text: str) -> None:
    """Записать реплику в shadow-лог, не задерживая ответ.

    Нужен и для игровых реплик: они уходят в `play_move` и `return` раньше
    общего shadow-хука, из-за чего статистика теряла игру.
    """
    try:
        from modules.life_shadow import observe_message
        asyncio.get_running_loop().create_task(
            asyncio.to_thread(observe_message, user_id, text)
        )
    except Exception as exc:
        log.debug("life shadow hook skipped: %s", exc)

# ─── Lazy imports to avoid circular dependency ───────────


#: Прямая просьба закрыть игру. Не игровой ход, а команда остановки.
_GAME_CLOSE_RE = re.compile(
    r"(закрой\s+(?:игру|фолыч|fallout)|заканчивай\s+(?:игру|играть)|"
    r"хватит\s+играть|выйди\s+из\s+игры|заверши\s+игру|"
    r"прекрати\s+играть|выключи\s+игру)",
    re.IGNORECASE,
)


def _is_game_close_request(text: str) -> bool:
    return bool(_GAME_CLOSE_RE.search(text or ""))


_GAME_META_RE = re.compile(
    r"\b(как\s+(?:тебе|прошл|игра)|что\s+(?:там|по\s+игре|интересн)|"
    r"расскажи|поделись|впечатлен|опыт|понрав|трудно|страшно|весело|"
    r"скучно|как\s+оно|что\s+делаешь\s+в\s+игре)\b",
    re.IGNORECASE,
)
_GAME_ACTION_RE = re.compile(
    r"\b(иди|идти|дверь|обыскать|атака|атакуй|подойти|взять|применить|"
    r"конец_хода|авто_бой|бежать|поиграй|играй|запусти|открой|играть)\b",
    re.IGNORECASE,
)


def _is_game_meta_question(text: str) -> bool:
    """Вопрос ОБ игре, а не команда игре. Такой текст не должен стать ходом."""
    t = text or ""
    return bool(_GAME_META_RE.search(t)) and not bool(_GAME_ACTION_RE.search(t))


def _strip_response_markers(text: str) -> str:
    """Remove [STICKER:...]/STICKER: .../[DRAW:...]/song-tag markers from bot text."""
    if not text:
        return text
    text = re.sub(r'\[STICKER[^\]]*\]?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\[DRAW[^\]]*\]?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\[RELAY[^\]]*\]?', '', text, flags=re.IGNORECASE)
    # Осознанная запись в дневник — служебный маркер, в чат уходить не должен.
    text = re.sub(r'\[(?:DIARY|ДНЕВНИК)[^\]]*\]?', '', text, flags=re.IGNORECASE)
    # Просьба о значении слова (2026-10-07) — обрабатывается отдельно, в чат не идёт.
    text = re.sub(r'\[(?:СЛОВО|WORD)[^\]]*\]?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(?<![\w])STICKER[\s:：]*[^\s<\]\[]+', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\[(Verse|Chorus|Bridge|Outro)', '', text, flags=re.IGNORECASE)
    # Её же команды из промпта (/стих, /song, /draw). Она пишет их прямо в тексте, а в
    # чат они попадать не должны: 10.10.2026 владелец получил «/стих Парадокс искренности
    # в мире имитации» — да ещё дважды.
    text = re.sub(
        r'(?im)(?:^|\s)/(?:стих|стихи|поэма|poem|песня|песню|song|draw|нарисовать|рисунок)'
        r'\b[^\n]*$', '', text,
    )
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _extract_diary_marker(text: str):
    """Достаёт её осознанную запись в дневник из ответа.

    Владелец хотел, чтобы дневник был ВЫБОРОМ Анжелы, а не ночной рутиной:
    «это та часть которая должна была ей осознанно выбираться и фиксироваться …
    представляла физическую книжку в своём мире … должна была туда писать что то
    что точно хотела бы сохранить и если что открыть прочесть».

    Поэтому запись пишется только тогда, когда ОНА сама поставила маркер
    [ДНЕВНИК: ...] (или [DIARY: ...]). Возвращает (текст_записи, очищенный_ответ).
    """
    if not text:
        return None, text
    m = re.search(r'\[(?:DIARY|ДНЕВНИК)\s*:\s*(.+?)\]\s*', text,
                  re.IGNORECASE | re.DOTALL)
    if not m:
        return None, text
    entry = re.sub(r'\s+', ' ', m.group(1)).strip()
    cleaned = (text[:m.start()] + " " + text[m.end():]).strip()
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return (entry or None), cleaned


_WORD_REQUEST_RE = re.compile(r'\[(?:СЛОВО|WORD)\s*:\s*([^\]\n]{2,40})\]', re.IGNORECASE)


def _extract_word_request(text: str):
    """Её просьба о значении слова: `[СЛОВО: шнырь]`.

    Зачем так, а не «подкладывать словарь по словам из реплики» (2026-10-07).
    Соблазн проверен и отброшен: в словаре жаргона полно ОБЫЧНЫХ слов как
    заголовков (БАНЯ, АРБУЗ, БЕДА, БАНК), и на «пойду в баню» она получала бы
    «БАНЯ — приёмник-распределитель». А детектор «незнакомых слов» не работает
    ещё раньше: обычный морфологический словарь знает 31 из 42 типичных блатных
    слов (шнырь, малява, феня, мусора, шконка) — незнакомо не слово, а значение.

    Поэтому решает она сама (маркер описан в `system_prompt.txt`): транспорт
    достаёт статью и просит ответ заново, уже со справкой. Возвращает
    (слово, очищенный_ответ).
    """
    if not text:
        return None, text
    m = _WORD_REQUEST_RE.search(text)
    if not m:
        return None, text
    word = m.group(1).strip(" .,!?;:—-")
    cleaned = (text[:m.start()] + " " + text[m.end():]).strip()
    cleaned = re.sub(r'\s{2,}', ' ', cleaned).strip()
    return (word or None), cleaned


async def _resolve_word_request(user_id: int, name: str, user_text: str,
                                response: str) -> str:
    """Она попросила значение слова — дать справку и попросить ответ заново.

    Стоимость: ноль в обычных репликах (маркера нет — выходим сразу) и один
    дополнительный прогон модели в редком случае, когда слово действительно
    непонятно. Так словарь не мешает там, где она и так знает значение.
    """
    word, cleaned = _extract_word_request(response)
    if not word:
        return response
    try:
        from modules.working_memory import jargon_article
        article = jargon_article(word, limit=1)
    except Exception as e:
        log.error("WORD lookup error: %s", e)
        return cleaned
    if not article:
        log.info("WORD: спросила про «%s», в словаре нет", word)
        return cleaned
    log.info("WORD: справка по «%s» (%d знаков) — переспрашиваю",
             word, len(article))
    note = ("Справка из словаря (ты сама попросила значение слова — это НЕ тема "
            "разговора, а то, что нужно понять; не пересказывай статью списком, "
            "просто ответь по-человечески):\n- " + article)
    try:
        from telegram.responses import generate_response
        again = await generate_response(user_id, name, user_text, extra_note=note)
        if again and again.strip():
            return again
    except Exception as e:
        log.error("WORD re-answer error: %s", e)
    return cleaned


def _extract_keywords(text: str) -> set:
    """Extract meaningful Russian words from text."""
    words = re.findall(r'[а-яёa-z]+', text.lower())
    stop = {'и','в','на','с','по','для','не','что','как','это','ты','я','мы','он','она',
            'есть','будет','могу','хочу','можешь','может','быть','когда','где','почему',
            'просто','ну','да','нет','ок','ой','а','но','или','если','уже','ещё','тоже'}
    return {w for w in words if len(w) > 3 and w not in stop}


def _maybe_update_goal_progress(user_id: int, text: str):
    """Check if message relates to any active goal and bump progress slightly."""
    try:
        from telegram.goals import get_goals_manager
        manager = get_goals_manager()
        goals = manager.get_active_goals()
        if not goals:
            return
        keywords = _extract_keywords(text)
        if not keywords:
            return
        for goal in goals:
            goal_keywords = _extract_keywords(goal.title + " " + goal.description)
            overlap = keywords & goal_keywords
            if not overlap:
                continue
            # Throttle: update at most once per 24 hours per goal
            updated_at = goal.updated_at or goal.created_at or "1970-01-01T00:00:00"
            try:
                last = datetime.fromisoformat(updated_at)
                if (datetime.now() - last).total_seconds() < 86400:
                    continue
            except Exception:
                pass
            if goal.progress >= 1.0:
                continue
            new_progress = min(1.0, goal.progress + 0.05)
            manager.update_progress(
                goal.id,
                new_progress,
                f"Обсуждение в диалоге: {text[:60]}"
            )
    except Exception:
        pass
