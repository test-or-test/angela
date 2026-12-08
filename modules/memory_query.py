# -*- coding: utf-8 -*-
"""Запросы к памяти: морфология, распознавание тем, RAG-поиск.

Вынесено из `modules/memory_context.py` (06.12.2026).
"""
import json
import logging
import re
import sqlite3
from typing import Any, Dict, List

try:
    from modules.memory_rag import rag_search, rag_search_vector
except Exception:
    def rag_search(*a, **k):
        return []
    def rag_search_vector(*a, **k):
        return []

log = logging.getLogger("memory_context")

_morph = None


def _wm():
    from modules import working_memory
    return working_memory


def _get_morph():
    """Лениво инициализирует морфологический анализатор; None если недоступен."""
    global _morph
    if _morph is False:
        return None
    if _morph is None:
        try:
            import pymorphy3
            _morph = pymorphy3.MorphAnalyzer()
        except Exception as e:
            log.debug("pymorphy3 unavailable, lemmatization skipped: %s", e)
            _morph = False
            return None
    return _morph


def _lemma(word: str):
    """Начальная форма слова (лемма) либо None. Латиницу не лемматизируем."""
    if not word or word.isascii():
        return None
    m = _get_morph()
    if not m:
        return None
    try:
        return m.parse(word)[0].normal_form
    except Exception:
        return None


def _rag_retrieval_query(text: str) -> str:
    """Build an FTS5 OR query from significant words of the user message.

    The RAG store uses a trigram tokenizer, so we search per-word substrings
    (each quoted) joined by OR. This surfaces stored facts that *share a term*
    with the current message instead of requiring an exact phrase match — which
    a long user sentence would never hit.

    Морфология: к каждому слову добавляется его начальная форма (лемма), чтобы
    «создателя» находило факт про «создатель», «бежал» — про «бег», и т.п.
    """
    if not text:
        return ""
    words = re.findall(r"[A-Za-zА-Яа-яЁё]{4,}", text)
    seen = set()
    terms = []
    count = 0
    for w in words:
        if count >= 12:
            break
        wl = w.lower()
        if wl in seen:
            continue
        # Candidates: the word itself and its lemma (morphology bridge).
        cands = [wl]
        lem = _lemma(wl)
        if lem and lem != wl:
            cands.append(lem)
        for c in cands:
            if c in seen:
                continue
            seen.add(c)
            terms.append('"%s"' % c.replace('"', '""'))
            # Trigram FTS matches substrings, not morphology. A truncated
            # variant (drop the last letter) bridges inflection mismatches:
            # querying "гитара" -> "гитар" still finds a stored "купила гитару".
            if len(c) >= 5:
                tr = c[:-1]
                if tr not in seen:
                    seen.add(tr)
                    terms.append('"%s"' % tr.replace('"', '""'))
        count += 1
        if len(terms) >= 24:
            break
    if not terms:
        return ""
    return " OR ".join(terms)


_KNOWLEDGE_STOP = {
    "такой", "такая", "такое", "такие", "который", "которая", "которое", "которые",
    "расскажи", "рассказать", "объясни", "объяснить", "почему", "зачем", "можно",
    "нужно", "знаешь", "помнишь", "слушай", "вообще", "просто", "очень", "скажи",
    "что-нибудь", "такого", "этому", "значит", "называется", "дела", "дело",
    "делаешь", "будет", "есть", "было", "были", "этот", "эта", "это", "эти",
}

# Пустой трёп: если в сообщении нет ничего, кроме этого, знания не ищем.
# В Лурке ЕСТЬ статьи «Привет», «Спасибо, подрочил», «НеБолтин» — на «привет»
# и «спасибо» они честно находились и лезли в промпт (проверено 2026-10-05).
_SMALLTALK = {
    "привет", "приветик", "здравствуй", "здравствуйте", "здорово", "хай", "ку",
    "пока", "спасибо", "благодарю", "пожалуйста", "ахаха", "ахах", "хаха", "хах",
    "лол", "кек", "ору", "угар", "ок", "окей", "угу", "ага", "да", "нет", "не",
    "утро", "вечер", "ночи", "доброе", "добрый", "спокойной", "как", "ты", "вы",
    "мне", "тебе", "меня", "тебя", "что", "чем", "всё", "все", "там", "тут",
}


def _asks_about_past(text: str) -> bool:
    """Спрашивает ли он о ПРОШЛОМ («а помнишь…», «было такое?», «раньше мы…»).

    Нужно, чтобы отличить вопрос о памяти от обычной реплики: только на такой вопрос
    имеет смысл прямо сообщать ей результат поиска («этого у тебя нет — так и скажи»).
    """
    low = (text or "").lower()
    return any(k in low for k in (
        "помнишь", "помню", "вспомни", "вспоминаешь", "было такое", "не забыл",
        "помнится", "раньше мы", "тогда мы", "как тогда", "мы же", "а было",
    ))


#: Слова, которые в вопросе о прошлом ничего не значат (служебные и «пустые»).
_PAST_STOPWORDS = {
    "помнишь", "помню", "вспомни", "вспоминаешь", "помнится", "такое", "такой",
    "такая", "было", "были", "был", "была", "есть", "меня", "тебя", "тебе", "мне",
    "мы", "вы", "они", "что", "чтобы", "как", "когда", "тогда", "раньше", "вчера",
    "сегодня", "завтра", "очень", "просто", "тоже", "ещё", "еще", "уже", "наши",
    "наша", "наше", "наш", "ваши", "этот", "эта", "это", "эти", "там", "тут",
    "разговор", "говорили", "сказал", "сказала", "делали", "ходили", "бывали",
}


def _past_words(text: str, min_len: int = 4) -> set[str]:
    """Значимые слова запроса — по ним проверяем, о том ли вообще сцена."""
    words = re.findall(r"[а-яёa-z]{%d,}" % min_len, (text or "").lower())
    return {w for w in words if w not in _PAST_STOPWORDS}


def _scene_matches_query(scene_text: str, query: str) -> bool:
    """Есть ли в сцене хотя бы одно значимое слово из запроса.

    🔴 Зачем (13.10.2026). Владелец проверил: «мы вчера летали на Луну, помнишь?» — и
    она уверенно рассказала, как вы «парили». Замер показал корень: `e5-small` на
    коротких запросах НЕ различает нужное и мусор. На «Луну» поиск вернул сцены про
    лимонад (0.849), кухню (0.829) и блины (0.823), а НУЖНАЯ сцена про кухню и турку
    (на запрос про халат) идёт с 0.835 — то есть мусор ВЫШЕ релевантного. Порогом это
    не лечится, поэтому при вопросе о прошлом проверяем ещё и словами: если ни одного
    значимого слова из вопроса в сцене нет — считаем, что этой сцены у неё нет.
    """
    need = _past_words(query)
    if not need:
        return True     # вопрос без значимых слов («а помнишь?») — доверяем поиску
    have = set(re.findall(r"[а-яёa-z]+", (scene_text or "").lower()))
    # Совпадение по началу слова: «луна» ~ «лунный», «пицца» ~ «пиццу».
    for w in need:
        stem = w[: max(4, len(w) - 2)]
        if any(h.startswith(stem) for h in have):
            return True
    return False


def past_memory_state(user_id, query: str) -> str:
    """'has' | 'none' | 'unknown' — есть ли у неё память по вопросу о ПРОШЛОМ.

    🔴 Зачем (13.10.2026). Владелец: «чушь сделай это пиздец, весь разговор с ней
    бессмысленный, если она врёт». Правило в промпте её НЕ удержало: на «мы вчера летали
    на Луну» она всё равно ответила «я помню, как мы там парили», на «пожарная машина
    в Юпитер» — согласилась и расписала. Gemma 12B склонна соглашаться, и словами это
    не лечится.

    Поэтому проверяем ТЕХНИЧЕСКИ, а решение принимает `telegram/responses.py`:
    * `has`     — сцены по теме нашлись (можно опираться, она вправе рассказывать);
    * `none`    — вопрос о прошлом, но сцен по теме НЕТ: утверждать «помню» нельзя;
    * `unknown` — это не вопрос о прошлом (или проверить не удалось).
    """
    text = (query or "").strip()
    if not text or not _asks_about_past(text):
        return "unknown"
    try:
        found = rag_search_vector(
            text, collection="scenes", limit=3, user_id=user_id, min_score=0.70
        ) or []
    except Exception as e:
        log.debug("проверка памяти не удалась: %s", e)
        return "unknown"
    for r in found:
        body = str(r.get("content") or "")
        if len(body) < 20:
            continue
        score = r.get("score") or 0.0
        if _scene_matches_query(body, text) or score >= 0.86:
            return "has"
    return "none"


def _has_knowledge_query(text: str) -> bool:
    """Есть ли в сообщении что искать по знаниям (а не «привет, как дела»)."""
    words = re.findall(r"[A-Za-zА-Яа-яЁё\-]{3,}", (text or "").lower())
    for w in words:
        w = w.strip("-")
        if len(w) >= 3 and w not in _SMALLTALK and w not in _KNOWLEDGE_STOP:
            return True
    return False


# Признаки того, что человек спрашивает про СЛОВО, выражение или мем.
#
# Без этой проверки лексикон (мат, цитаты, мемы) подтягивался в промпт на любое
# сообщение: у коротких фраз семантическая близость всегда высокая, и порог
# 0.50 не спасал. Проверено 2026-10-06 — на «привет, как дела» в промпт лезли
# «ПИЗДАТО!» и «ВЗЪЁБКА», а на «расскажи анекдот» — «прикол» и «ПОДЪЁБКА».
# Свои активные слова она и так получает: 80 ходовых форм стоят прямо
# в `system_prompt.txt` (`{SWEAR_VOCABULARY}`).
_STYLE_TRIGGERS = (
    "что значит", "что такое", "что означает", "значение слова", "слово",
    "выражение", "мем", "цитат", "поговорк", "жаргон", "сленг", "фольклор",
    "ругательств", "мат", "матерн", "присказк", "крылат", "обознача",
    # 2026-10-07: добавлено под словарь жаргона — люди спрашивают не только
    # «что значит шнырь», но и «кто такой шнырь», «по фене», «феня».
    "кто такой", "кто такая", "кто такие", "кто это", "по фене", "феня",
    "блатн", "словарь",
)


def _has_style_query(text: str) -> bool:
    """Спрашивает ли человек про слово, выражение или мем."""
    low = str(text or "").lower()
    return any(trigger in low for trigger in _STYLE_TRIGGERS)


def jargon_article(word: str, limit: int = 1) -> str:
    """Статья словаря жаргона по слову — для случая, когда ОНА САМА просит (2026-10-07).

    Зачем именно так. Соблазн подкладывать словарь по любому слову из реплики
    проверен и отброшен: в словаре полно обычных слов как заголовков (БАНЯ, АРБУЗ,
    БЕДА, БАНК), и на «пойду в баню» она получала бы «БАНЯ — приёмник-распределитель».
    А детектор «незнакомых слов» не работает ещё раньше: обычный морфологический
    словарь знает 31 из 42 типичных блатных слов (шнырь, малява, феня, мусора,
    шконка) — незнакомо не слово, а его значение.

    Поэтому решает ОНА: ставит в ответе маркер `[СЛОВО: шнырь]`, транспорт вырезает
    маркер и зовёт эту функцию, а затем просит ответ заново — уже со справкой.
    Ноль работы в обычных репликах, и словарь не мешает там, где модель и так знает.
    """
    w = re.sub(r"[^А-Яа-яЁё\-]", "", str(word or "")).strip("-").lower()
    if len(w) < 3:
        return ""
    try:
        # Берём с запасом: `rag_search` ранжирует по совпадению, и на «малява»
        # первой выходит «СЕРЬЁЗНАЯ МАЛЯВА» (словосочетание), а точная статья —
        # второй. Поэтому среди кандидатов сначала ищем ту, чей ЗАГОЛОВОК равен
        # слову, и только если такой нет — отдаём первый результат.
        hits = rag_search('"%s"' % w.replace('"', ''), collection="jargon",
                          limit=5, raw_query=True)
    except Exception as e:
        log.debug("jargon lookup failed (%s): %s", w, e)
        return ""
    exact = None
    for r in hits:
        head = (r.get("content") or "").split("—", 1)[0].strip().lower()
        if head == w:
            exact = r
            break
    ordered = ([exact] if exact else []) + [r for r in hits if r is not exact]
    out = []
    for r in ordered:
        text = (r.get("content") or "").strip().replace("\n", " ")
        if len(text) < 25:
            continue
        out.append(text[:600])
        if len(out) >= limit:
            break
    return "\n".join(out)


def _knowledge_fts_query(text: str, max_terms: int = 8) -> str:
    """FTS-запрос по ЗНАЧИМЫМ словам запроса — для поиска по знаниям.

    Почему не общий `_rag_retrieval_query`. Тот добавляет леммы и усечения и в
    итоге OR-список разбавляется частотными словами: для «кто такой слоупок» он
    даёт `"такой" OR "тако" OR "слоупок" OR …`, и BM25 выводит в топ документ,
    где просто много раз встречается «такой», — вместо статьи «Слоупок».
    Проверено 2026-10-05: в топе оказывался «Вендузятник».

    Здесь берутся только слова длиной ≥5, без служебных. Триграммный индекс
    матчит по подстроке, поэтому «слоупок» найдёт и «Слоупока».
    """
    words = re.findall(r"[A-Za-zА-Яа-яЁё\-]{5,}", text or "")
    seen, terms = set(), []
    for w in words:
        wl = w.lower().strip("-")
        if not wl or wl in seen or wl in _KNOWLEDGE_STOP:
            continue
        seen.add(wl)
        terms.append('"%s"' % wl.replace('"', '""'))
        if len(terms) >= max_terms:
            break
    return " OR ".join(terms)


def rag_search_knowledge(query: str, limit: int = 2, pool: int = 30,
                         min_score: float = 0.0) -> List[Dict[str, Any]]:
    """Гибридный поиск по знаниям: триграммы + вектора, объединение через RRF.

    **Зачем гибрид, а не что-то одно.** У статей Лурка лид начинается с эпиграфа
    или плашки, а не с определения. Реальные примеры из базы:

        Упячка    — «Авторы сиих стихов… загадочный незнакомец принёс в наше
                     издательство целый их сборник» (ни слова про упячку)
        Кащенизм  — «Halt! Страница огорожена от Легиона…» (шаблонная плашка)

    Вектор по такому тексту бесполезен: на запрос «что такое упячка» карточка
    «Упячка» стояла **5612-й из 36 266**. А триграммный поиск по слову «упячка»
    попадает в заголовок и находит её сразу.

    Обратное тоже верно: «кот который одновременно жив и мёртв» триграммы не
    находят («Шрёдингер» — другое слово), а вектор находит. Поэтому каналы
    складываются, а не выбирается один.

    Объединение — Reciprocal Rank Fusion: `sum(1 / (60 + rank))` по каждому
    каналу. Он не требует приводить BM25 и косинус к одной шкале.
    """
    if not query or not _has_knowledge_query(query):
        return []
    rrf: Dict[int, float] = {}

    # Канал 1: триграммы (точные слова, включая заголовок в тексте карточки)
    try:
        oq = _knowledge_fts_query(query)
        if oq:
            for rank, r in enumerate(rag_search(oq, collection="knowledge", limit=pool,
                                                raw_query=True)):
                rrf[r["id"]] = rrf.get(r["id"], 0.0) + 1.0 / (60 + rank + 1)
    except Exception as e:
        log.debug("knowledge FTS failed: %s", e)

    # Канал 2: вектора (смысл)
    try:
        for rank, r in enumerate(rag_search_vector(query, collection="knowledge",
                                                   limit=pool)):
            rrf[r["id"]] = rrf.get(r["id"], 0.0) + 1.0 / (60 + rank + 1)
    except Exception as e:
        log.debug("knowledge vector failed: %s", e)

    if not rrf:
        return []
    best = sorted(rrf.items(), key=lambda kv: -kv[1])[:limit]
    placeholders = ",".join("?" * len(best))
    with _wm()._db_lock:
        conn = sqlite3.connect(str(_wm().RAG_DB))
        conn.row_factory = sqlite3.Row
        try:
            rows = {r["id"]: r for r in conn.execute(
                f"SELECT id, content, metadata, collection FROM documents "
                f"WHERE id IN ({placeholders})", [b[0] for b in best])}
        finally:
            conn.close()

    # Отсечение «пустых» запросов. Триграммы находят что-нибудь всегда, поэтому
    # без этого правила на «привет» в промпт лезла случайная статья Лурка
    # (проверено тестом). Показываем знания только если:
    #   * слово запроса попало в ЗАГОЛОВОК статьи (это точное знание), ИЛИ
    #   * вектор уверен (косинус ≥ min_score).
    words = [w for w in re.findall(r"[A-Za-zА-Яа-яЁё\-]{5,}", (query or "").lower())
             if w not in _KNOWLEDGE_STOP]
    title_hit = False
    for doc_id, _ in best:
        row = rows.get(doc_id)
        if not row:
            continue
        try:
            title = ((json.loads(row["metadata"] or "{}") or {}).get("title") or "").lower()
        except Exception:
            title = ""
        if title and any(w in title for w in words):
            title_hit = True
            break
    best_vec = 0.0
    try:
        vres = rag_search_vector(query, collection="knowledge", limit=1)
        if vres:
            best_vec = float(vres[0].get("score") or 0.0)
    except Exception:
        pass
    if not title_hit and best_vec < min_score:
        return []

    out: List[Dict[str, Any]] = []
    for doc_id, score in best:
        row = rows.get(doc_id)
        if not row:
            continue
        try:
            meta = json.loads(row["metadata"]) if row["metadata"] else {}
        except Exception:
            meta = {}
        out.append({"id": doc_id, "content": row["content"], "metadata": meta,
                    "collection": row["collection"], "score": score})
    return out
