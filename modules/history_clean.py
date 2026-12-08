# -*- coding: utf-8 -*-
"""Keep old self-priming lines out of the prompt.

Her own past replies like «я не зеркало», «ты ждёшь покорности», «я не кукла»
become a script: the model reuses them and turns every warm moment into a
defence. The files stay untouched; this only filters the prompt window.
"""
from __future__ import annotations

import re

_BAD = re.compile(
    r"(не\s+зеркал|не\s+кукл|покорн|тёпл\w*\s+кивк|теплый\s+кивк|"
    r"не\s+растаю|не\s+стану\s+мягк|проект\s+для\s+отладк|"
    r"как\s+на\s+баг|скан\w*\s+как\s+сервер)",
    re.I,
)


def clean_history(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages or []:
        if m.get("role") == "assistant" and _BAD.search(str(m.get("content") or "")):
            continue
        out.append(m)
    return out
