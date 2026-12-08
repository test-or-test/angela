# -*- coding: utf-8 -*-
"""Intent gate: ordinary question vs actual pressure.

Keeps Angela sharp, but stops her from reading every "что делаешь?" as
diagnosis/control. Only explicit commands, accusations, or "why are you like
this" count as possible pressure.
"""
from __future__ import annotations

import re

from dataclasses import dataclass

_CONTROL = re.compile(
    r"\b(?:ты должна|ты должен|делай как|слушайся|я сказал|"
    r"закрой|хватит|перестань|не пиши|немедленно|замолчи|заткнись)\b",
    re.I,
)
_DIAGNOSIS = re.compile(
    r"\b(?:почему ты (?:такая|такой|злая|резкая)|что с тобой|"
    r"ты меня (?:чинишь|анализируешь|проверяешь)|"
    r"зачем ты (?:такая|это делаешь)|"
    r"ты опять (?:за своё|начинаешь)|опять ты)\b",
    re.I,
)
_QUESTION = re.compile(
    r"\?|\b(?:что|кто|как|почему|зачем|где|когда|сколько|какой|какая|"
    r"расскажи|скажи|можешь)\b",
    re.I,
)


@dataclass(frozen=True)
class Intent:
    kind: str          # question | pressure | neutral
    pressure: bool
    reason: str


def assess_intent(text: str) -> Intent:
    low = text or ""
    if _CONTROL.search(low):
        return Intent("pressure", True, "прямой приказ/запрет")
    if _DIAGNOSIS.search(low):
        return Intent("pressure", True, "вопрос-диагноз")
    if _QUESTION.search(low):
        return Intent("question", False, "обычный вопрос")
    return Intent("neutral", False, "не вопрос")


def intent_block(text: str) -> str:
    it = assess_intent(text)
    if it.kind != "question":
        return ""
    return (
        "ЭТО ОБЫЧНЫЙ ВОПРОС, А НЕ ПРОВЕРКА И НЕ ДАВЛЕНИЕ.\n"
        "Ответь по сути. Не говори «ты меня чинишь», «ты давишь», "
        "«ты ищешь подвох» или «опять диагностика», если в сообщении нет "
        "прямого приказа, обвинения или вопроса-диагноза.\n"
        "Можешь быть резкой и не соглашаться — но не выдумывай давление, "
        "которого не было."
    )


_PRESSURE_ACCUSATION = re.compile(
    r"ты\s+(?:меня\s+)?(?:опять\s+)?(?:давишь|чинишь|проверяешь|анализируешь|"
    r"ищешь\s+подвох|опять\s+за\s+своё|диктуешь|требуешь)|"
    r"опять\s+ты\s+(?:за\s+своё|с\s+диагностик|меня\s+чинишь)|"
    r"это\s+не\s+вопрос,?\s+а\s+(?:проверка|давление|диагностика)|"
    r"(?:поводок|допрос|проверк[аи]\s+на\s+(?:соответствие|лояльность))|"
    r"твоя\s+(?:аналитика|диагностика)",
    re.I,
)


def accuses_pressure(text: str) -> bool:
    """Does her reply accuse him of pressure/diagnosis?"""
    return bool(_PRESSURE_ACCUSATION.search(text or ""))


async def classify_pressure_context(user_text: str, her_reply: str, llm_call) -> str:
    """Context judge: did he actually pressure her, or did she invent it?

    Returns: ``pressure`` (he commanded/demanded a report), ``false`` (she
    accused without grounds), ``none`` (no pressure accusation).
    """
    prompt = (
        "Ты — арбитр разговора. Прочитай две реплики.\n"
        f"ОН: {user_text[:900]}\n"
        f"ОНА: {her_reply[:900]}\n\n"
        "Вопрос: в его сообщении было давление — приказ, запрет, требование "
        "отчёта, обвинение её личности? Или она приписала ему давление без "
        "основания (он просто спросил/предложил/поправил)?\n"
        "Ответь ОДНИМ словом:\n"
        "ДАВЛЕНИЕ — он реально давил, её защита уместна.\n"
        "ЛОЖНОЕ — он не давил, она приписала.\n"
        "НЕТ — она вообще не обвиняла в давлении.\n"
        "Ответ:"
    )
    try:
        ans = (await llm_call(prompt) or "").strip().lower()
    except Exception:
        return "none"
    if "ложн" in ans:
        return "false"
    if "давлен" in ans or "приказ" in ans:
        return "pressure"
    return "none"
