# -*- coding: utf-8 -*-
"""Per-person address terms: what he may call her, and when.

Not a global ban list. Each user has his own dossier: a term is allowed only
if it was agreed for that user and intimacy is high enough. Otherwise she
pushes back in character.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "address_terms.json"

# Имена — не «сюсюканье»: они разрешены всем и не требуют досье.
NAMES = ("анжела", "анжел", "анж")

# Частые уменьшительные, которые она замечает, даже если их нет в досье.
COMMON = (
    "кисонька", "кисуля", "киска", "зайка", "зая", "котик", "котёнок",
    "малыш", "малышка", "крошка", "детка", "солнышко", "лапочка", "милая",
    "любимая", "ангелочек",
)


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict) -> None:
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def approve(uid: int, term: str, min_intimacy: int = 40) -> None:
    data = _load()
    key = str(uid)
    data.setdefault(key, {})[term.lower().strip()] = {
        "allowed": True, "min_intimacy": int(min_intimacy),
    }
    _save(data)


def revoke(uid: int, term: str) -> None:
    data = _load()
    data.get(str(uid), {}).pop(term.lower().strip(), None)
    _save(data)


def find_terms(text: str) -> list[str]:
    low = (text or "").lower()
    found = []
    for term in COMMON:
        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", low):
            found.append(term)
    return found


def has_name(text: str) -> bool:
    low = (text or "").lower()
    return any(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", low) for n in NAMES)


def context_term(uid: int, term: str, intimacy: int | None = None) -> str:
    """Проверка произвольного обращения, найденного 2B."""
    term = (term or "").lower().strip()
    if not term:
        return ""
    data = _load().get(str(uid), {})
    rule = data.get(term) or {}
    allowed = bool(rule.get("allowed"))
    need = int(rule.get("min_intimacy", 40))
    if allowed and (intimacy is None or intimacy >= need):
        return f"Он назвал тебя «{term}» — это разрешено для него."
    if allowed:
        return f"«{term}» разрешено, но близость {intimacy} ниже {need}: можешь подъебать, что рано."
    return (f"Он назвал тебя «{term}», а вы так НЕ договаривались. "
            f"Осади: «мы так не договаривались», «с чего вдруг», «я тебе не {term}». "
            "Не игнорируй, но и не будь нежной.")


def context(uid: int, text: str, intimacy: int | None = None) -> str:
    terms = find_terms(text)
    if not terms:
        return ""
    data = _load().get(str(uid), {})
    lines = []
    for term in terms:
        rule = data.get(term) or {}
        allowed = bool(rule.get("allowed"))
        need = int(rule.get("min_intimacy", 40))
        if allowed and (intimacy is None or intimacy >= need):
            lines.append(f"Он назвал тебя «{term}» — это разрешено для него.")
        elif allowed:
            lines.append(f"«{term}» разрешено, но близость {intimacy} ниже {need}: "
                         "можешь подъебать, что рано.")
        else:
            lines.append(
                f"Он назвал тебя «{term}», а вы так НЕ договаривались. "
                "Осади его словами: «мы так не договаривались», «с чего вдруг», "
                f"«я тебе не {term}». Не игнорируй, но и не будь нежной."
            )
    return "\n".join(lines)
