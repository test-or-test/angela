# -*- coding: utf-8 -*-
"""Конфиг v0.2: angela.toml + переменные окружения (env главнее)."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    base_url: str
    model: str
    persona: str
    data_dir: Path
    max_history: int = 40
    mock: bool = False
    http_token: str = ""
    max_body: int = 65536

    @classmethod
    def from_env(cls, path: str | Path | None = None) -> "Config":
        file_cfg: dict = {}
        p = Path(path or os.getenv("ANGELA_CONFIG", "angela.toml"))
        if p.exists():
            try:
                file_cfg = tomllib.loads(p.read_text(encoding="utf-8"))
            except Exception:
                file_cfg = {}
        return cls(
            base_url=os.getenv(
                "ANGELA_BASE_URL",
                str(file_cfg.get("base_url", "http://127.0.0.1:8080/v1")),
            ).rstrip("/"),
            model=os.getenv("ANGELA_MODEL", str(file_cfg.get("model", "local"))),
            persona=os.getenv("ANGELA_PERSONA", str(file_cfg.get("persona", "default"))),
            data_dir=Path(os.getenv(
                "ANGELA_DATA_DIR", str(file_cfg.get("data_dir", "data")))),
            max_history=int(os.getenv(
                "ANGELA_MAX_HISTORY", str(file_cfg.get("max_history", 40)))),
            mock=str(os.getenv("ANGELA_MOCK", file_cfg.get("mock", False))).lower()
            in ("1", "true", "yes", "on"),
            http_token=os.getenv("ANGELA_HTTP_TOKEN", ""),
            max_body=int(os.getenv("ANGELA_MAX_BODY", "65536")),
        )


def write_config(path: Path, cfg: Config) -> None:
    path.write_text(
        "\n".join([
            f'base_url = "{cfg.base_url}"',
            f'model = "{cfg.model}"',
            f'persona = "{cfg.persona}"',
            f'data_dir = "{cfg.data_dir}"',
            f"max_history = {cfg.max_history}",
            f"mock = {'true' if cfg.mock else 'false'}",
            "",
        ]),
        encoding="utf-8",
    )
