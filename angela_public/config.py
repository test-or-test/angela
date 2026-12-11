# -*- coding: utf-8 -*-
"""Конфиг v0.1: только окружение и разумные дефолты."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    base_url: str
    model: str
    persona: str
    data_dir: Path
    max_history: int = 40

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            base_url=os.getenv("ANGELA_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/"),
            model=os.getenv("ANGELA_MODEL", "local"),
            persona=os.getenv("ANGELA_PERSONA", "default"),
            data_dir=Path(os.getenv("ANGELA_DATA_DIR", "data")),
            max_history=int(os.getenv("ANGELA_MAX_HISTORY", "40")),
        )
