# -*- coding: utf-8 -*-
"""Persona pack: манифест, промпт, примеры. Без кода в персоне."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Persona:
    name: str
    description: str
    language: str
    voice: str
    system: str
    examples: tuple[dict, ...] = ()


def persona_dir(name: str) -> Path:
    path = ROOT / "personas" / name
    if not path.is_dir():
        raise FileNotFoundError(f"persona not found: {path}")
    return path


def list_personas() -> list[str]:
    base = ROOT / "personas"
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if (p / "system_prompt.txt").exists())


def load(name: str) -> Persona:
    path = persona_dir(name)
    manifest = {}
    mf = path / "persona.json"
    if mf.exists():
        manifest = json.loads(mf.read_text(encoding="utf-8"))
    system = (path / "system_prompt.txt").read_text(encoding="utf-8").strip()
    examples = []
    ex = path / "examples.jsonl"
    if ex.exists():
        for line in ex.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                examples.append(json.loads(line))
    return Persona(
        name=str(manifest.get("name") or name),
        description=str(manifest.get("description") or ""),
        language=str(manifest.get("language") or "ru"),
        voice=str(manifest.get("voice") or ""),
        system=system,
        examples=tuple(examples),
    )


def system_prompt(name: str) -> str:
    return load(name).system


def system_with_examples(name: str) -> str:
    p = load(name)
    if not p.examples:
        return p.system
    lines = [p.system, "", "ПРИМЕРЫ ГОЛОСА (не копируй дословно):"]
    for ex in p.examples:
        u = str(ex.get("user") or "").strip()
        a = str(ex.get("assistant") or "").strip()
        if u and a:
            lines.append(f"— Он: {u}\n  Ты: {a}")
    return "\n".join(lines)
