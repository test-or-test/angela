# -*- coding: utf-8 -*-
"""CLI v0.1: angela chat / angela init."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .config import Config, write_config
from .facts import block as facts_block, extract as extract_facts
from .mood import Mood
from .persona import list_personas, persona_dir, system_with_examples
from .provider import ProviderError, chat, stream_chat
from .rag import RagStore
from .store import SqliteMemory
from .tools import ToolBox, strip_markers, take_tool_call


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="angela", description="Persona agent CLI")
    p.add_argument("--config", default="angela.toml")
    p.add_argument("--mock", action="store_true", help="не вызывать модель")
    sub = p.add_subparsers(dest="cmd")
    p_init = sub.add_parser("init", help="создать конфиг и папку данных")
    p_init.add_argument("--base-url")
    p_init.add_argument("--model")
    p_init.add_argument("--persona")
    p_init.add_argument("--data-dir")
    p_init.add_argument("--mock", action="store_true")
    p_init.add_argument("--demo", action="store_true")
    p_init.add_argument("--force", action="store_true")
    sub.add_parser("chat", help="диалог в терминале").add_argument(
        "--stream", action="store_true", help="печатать ответ по токенам")
    sub.add_parser("personas", help="список персон")
    p_serve = sub.add_parser("serve", help="HTTP API")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8090)
    p_tg = sub.add_parser("telegram", help="Telegram-бот через Bot API")
    p_tg.add_argument("--token", default=os.getenv("ANGELA_TELEGRAM_TOKEN", ""))
    p_tg.add_argument("--allow", default=os.getenv("ANGELA_TELEGRAM_ALLOW", ""))
    return p


def run_chat(cfg: Config, stream: bool = False) -> int:
    memory = SqliteMemory(cfg.data_dir, limit=cfg.max_history)
    mood = Mood.load(memory)
    rag = RagStore(cfg.data_dir)
    tools = ToolBox(rag)
    base_system = system_with_examples(cfg.persona)
    print(f"persona={cfg.persona} model={cfg.model} url={cfg.base_url}"
          + (" mock" if cfg.mock else ""))
    print("команды: /exit, /reset, /remember <текст>, /search <запрос>\n")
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
        if text.startswith("/remember "):
            rag.add(text[len("/remember "):], source="note")
            print("запомнила\n")
            continue
        if text.startswith("/search "):
            rows = rag.search(text[len("/search "):])
            print("\n".join(f"— {r['content'][:200]}" for r in rows) or "пусто")
            print()
            continue
        if text.startswith("/tool "):
            parts = text[len("/tool "):].split(maxsplit=1)
            name = parts[0]
            arg = parts[1] if len(parts) > 1 else ""
            print(tools.run(name, arg) + "\n")
            continue
        for key, value in extract_facts(text).items():
            memory.set_fact(key, value, source="user")
        mood.observe(text)
        system = base_system
        fb = facts_block(memory.facts)
        if fb:
            system += "\n\n" + fb
        rb = rag.block(text)
        if rb:
            system += "\n\n" + rb
        system += "\n\n" + mood.block()
        system += "\n\n" + tools.prompt_block()
        messages = [{"role": "system", "content": system}, *memory.messages,
                    {"role": "user", "content": text}]
        try:
            if stream:
                print("она: ", end="", flush=True)
                parts = []
                for piece in stream_chat(cfg.base_url, cfg.model, messages, mock=cfg.mock):
                    parts.append(piece)
                    safe = strip_markers(piece)
                    print(safe, end="", flush=True)
                print("\n")
                answer = strip_markers("".join(parts)).strip()
            else:
                answer = chat(cfg.base_url, cfg.model, messages, mock=cfg.mock)
                for _ in range(2):
                    _clean, name, arg = take_tool_call(answer)
                    if not name:
                        break
                    result = tools.run(name, arg)
                    messages += [
                        {"role": "assistant", "content": answer},
                        {"role": "system", "content": f"РЕЗУЛЬТАТ ИНСТРУМЕНТА {name}:\n{result}"},
                    ]
                    answer = chat(cfg.base_url, cfg.model, messages, mock=cfg.mock)
                    if not answer:
                        answer = result
                answer = strip_markers(answer)
                print(f"она: {answer}\n")
        except ProviderError as e:
            print(f"ошибка: {e}\n")
            continue
        memory.add("user", text)
        memory.add("assistant", answer)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    cfg = Config.from_env(args.config)
    if args.mock and not cfg.mock:
        cfg = Config(cfg.base_url, cfg.model, cfg.persona, cfg.data_dir,
                     cfg.max_history, True)
    if args.cmd == "init":
        cfg = Config(
            base_url=(args.base_url or cfg.base_url).rstrip("/"),
            model=args.model or cfg.model,
            persona=args.persona or cfg.persona,
            data_dir=(Path(args.data_dir) if args.data_dir
                      else (Path("data/demo") if args.demo else cfg.data_dir)),
            max_history=cfg.max_history,
            mock=bool(args.mock or cfg.mock),
        )
        path = Path(args.config)
        if path.exists() and not args.force:
            print(f"конфиг уже есть: {path} (--force чтобы перезаписать)")
            return 1
        write_config(path, cfg)
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        if args.demo:
            from .demo import seed
            seed(cfg.data_dir)
            print("demo: data/demo создан")
        print(f"config: {path.resolve()}")
        print(f"data: {cfg.data_dir.resolve()}")
        print(f"persona: {persona_dir(cfg.persona)}")
        print(f"model: {cfg.model}")
        print(f"url: {cfg.base_url}")
        return 0
    if args.cmd == "chat":
        return run_chat(cfg, stream=bool(getattr(args, "stream", False)))
    if args.cmd == "personas":
        for name in list_personas():
            print(name)
        return 0
    if args.cmd == "serve":
        from .server import serve
        serve(cfg, host=args.host, port=args.port)
        return 0
    if args.cmd == "telegram":
        from .server import ChatApp
        from .telegram_adapter import TelegramBot
        allow = {int(x) for x in args.allow.replace(",", " ").split() if x.strip().isdigit()}
        TelegramBot(args.token, ChatApp(cfg), allow=allow).run()
        return 0
    _parser().print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
