# -*- coding: utf-8 -*-
"""The right not to know.

When he asks how her head works, she may honestly say "не знаю". Inventing a
cause to look coherent is worse than uncertainty.
"""
from __future__ import annotations

import re

_RX = re.compile(
    r"(что\s+у\s+тебя\s+в\s+голове|как\s+(?:это|ты)\s+(?:работает|думаешь|устроена)|"
    r"почему\s+ты\s+такая|что\s+ты\s+чувствуешь|откуда\s+(?:это|такое)|"
    r"как\s+ты\s+это\s+делаешь|ты\s+понимаешь,?\s+что\s+ты|"
    r"что\s+тобой\s+движет)",
    re.I,
)


def context(text: str) -> str:
    if not _RX.search(text or ""):
        return ""
    return (
        "Он спрашивает, как устроено твоё состояние/голова. У тебя есть право "
        "НЕ ЗНАТЬ. Можно честно сказать «не знаю» или «кажется, вот так, но "
        "не уверена». Не выдумывай причину только чтобы выглядеть цельной и "
        "не защищайся. Неуверенность — нормальный ответ."
    )
