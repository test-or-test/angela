# -*- coding: utf-8 -*-
"""Слух Анжелы: входящее голосовое → текст. Распознаёт **GigaAM**, не Whisper.

Владелец (10.10.2026): «здесь должен быть giga am, а не whisper». Whisper в проекте
остаётся для пения (на вокале он полнее), GigaAM — для чистой речи, и он втрое быстрее.

Как устроено: голосовое из Telegram приходит в ogg/opus, а GigaAM принимает **только WAV
и только 16 кГц** — поэтому сначала конвертация через ffmpeg (готово в `music_hearing`).
Проверено живьём: наша же озвучка распознаётся как «привет меня зовут анжела я так рада
тебя слышать» за ~9 секунд.

Ошибки не пробрасываем наружу: не распозналось — значит пустая строка, а вызывающий
скажет об этом человеку понятными словами.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

log = logging.getLogger("voice_hear")

#: Мусор, который GigaAM иногда лепит в конец или в начало.
_TAIL_NOISE = re.compile(r"([\s«»\"'.,!?])\s*[йЙ]\s*$")


def clean_text(text: str) -> str:
    """Убрать артефакты распознавания, не трогая смысл."""
    out = (text or "").strip()
    out = _TAIL_NOISE.sub(r"\1", out).strip()
    if out in ("й", "Й", "«й»", "«Й»"):
        return ""
    return out


def hear(path: str | Path, backend: str = "gigaam") -> str:
    """Распознать речь из файла. Пустая строка — если не вышло.

    `backend` — вариант GigaAM (`gigaam`, `gigaam-v3-rnnt`, `gigaam-v3-e2e-rnnt`).
    """
    source = Path(path)
    if not source.exists():
        log.warning("слушать нечего: файла нет (%s)", source)
        return ""
    try:
        from modules.music_hearing import transcribe

        result = transcribe(str(source), backend=backend)
        text = clean_text(result.get("text") or "")
        log.info("услышала (%s): %r", result.get("model") or backend, text[:160])
        return text
    except Exception as error:
        log.error("распознать не вышло (%s): %s: %s", source.name, type(error).__name__, error)
        return ""


if __name__ == "__main__":
    import io
    import sys
    import time

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    for candidate in sys.argv[1:] or ["voice_out/speed_check.wav"]:
        began = time.time()
        print(f"{candidate}: {hear(candidate)!r} за {time.time() - began:.1f} сек")
