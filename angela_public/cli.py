# -*- coding: utf-8 -*-
"""CLI v0.1: angela chat / angela init."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Config, write_config
from .persona import list_personas, persona_dir, system_with_examples
from .provider import ProviderError, chat
from .store import SqliteMemory


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="angela", description="Persona agent CLI")
    p.add_argument("--config", default="angela.toml")
    sub = p.add_subparsers(dest="cmd")
    p_init = sub.add_parser("init", help="создать конфиг и папку данных")
    p_init.add_argument("--base-url")
    p_init.add_argument("--model")
    p_init.add_argument("--persona")
    p_init.add_argument("--data-dir")
    p_init.add_argument("--force", action="store_true")
    sub.add_parser("chat", help="диалог в терминале")
    sub.add_parser("personas", help="список персон")
    p_serve = sub.add_parser("serve", help="HTTP API")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8090)
    return p


def run_chat(cfg: Config) -> int:
    memory = SqliteMemory(cfg.data_dir, limit=cfg.max_history)
    system = system_with_examples(cfg.persona)
    print(f"persona={cfg.persona} model={cfg.model} url={cfg.base_url}")
    print("команды: /exit, /reset\n")
    while True:
        try:
            text = input("ты: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("/exit", "/quit"):
            return 0
        if text == "/reset":
            memory.clear()
            print("память очищена\n")
            continue
        messages = [{"role": "system", "content": system}, *memory.messages,
                    {"role": "user", "content": text}]
        try:
            answer = chat(cfg.base_url, cfg.model, messages)
        except ProviderError as e:
            print(f"ошибка: {e}\n")
            continue
        print(f"она: {answer}\n")
        memory.add("user", text)
        memory.add("assistant", answer)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    cfg = Config.from_env(args.config)
    if args.cmd == "init":
        cfg = Config(
            base_url=(args.base_url or cfg.base_url).rstrip("/"),
            model=args.model or cfg.model,
            persona=args.persona or cfg.persona,
            data_dir=Path(args.data_dir) if args.data_dir else cfg.data_dir,
            max_history=cfg.max_history,
        )
        path = Path(args.config)
        if path.exists() and not args.force:
            print(f"конфиг уже есть: {path} (--force чтобы перезаписать)")
            return 1
        write_config(path, cfg)
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        print(f"config: {path.resolve()}")
        print(f"data: {cfg.data_dir.resolve()}")
        print(f"persona: {persona_dir(cfg.persona)}")
        print(f"model: {cfg.model}")
        print(f"url: {cfg.base_url}")
        return 0
    if args.cmd == "chat":
        return run_chat(cfg)
    if args.cmd == "personas":
        for name in list_personas():
            print(name)
        return 0
    if args.cmd == "serve":
        from .server import serve
        serve(cfg, host=args.host, port=args.port)
        return 0
    _parser().print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
