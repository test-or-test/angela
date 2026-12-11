# -*- coding: utf-8 -*-
"""Персона: системный промпт из personas/<name>/."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def persona_dir(name: str) -> Path:
    path = ROOT / "personas" / name
    if not path.is_dir():
        raise FileNotFoundError(f"persona not found: {path}")
    return path


def system_prompt(name: str) -> str:
    path = persona_dir(name) / "system_prompt.txt"
    if not path.exists():
        raise FileNotFoundError(f"system_prompt.txt not found: {path}")
    return path.read_text(encoding="utf-8").strip()
