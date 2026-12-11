# -*- coding: utf-8 -*-
"""HTTP-адаптер v0.1: /health и /chat без внешних зависимостей."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import Config
from .facts import block as facts_block, extract as extract_facts
from .mood import Mood
from .persona import system_with_examples
from .provider import ProviderError, chat, stream_chat
from .rag import RagStore
from .store import SqliteMemory
from .tools import ToolBox, take_tool_call


class ChatApp:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.memory = SqliteMemory(cfg.data_dir, limit=cfg.max_history)
        self.mood = Mood.load(self.memory)
        self.rag = RagStore(cfg.data_dir)
        self.tools = ToolBox(self.rag)
        self.base_system = system_with_examples(cfg.persona)

    def _messages(self, text: str) -> list[dict]:
        for key, value in extract_facts(text).items():
            self.memory.set_fact(key, value, source="user")
        self.mood.observe(text)
        system = self.base_system
        fb = facts_block(self.memory.facts)
        if fb:
            system += "\n\n" + fb
        rb = self.rag.block(text)
        if rb:
            system += "\n\n" + rb
        system += "\n\n" + self.mood.block()
        system += "\n\n" + self.tools.prompt_block()
        return [{"role": "system", "content": system}, *self.memory.messages,
                {"role": "user", "content": text}]

    def answer(self, text: str) -> str:
        messages = self._messages(text)
        reply = chat(self.cfg.base_url, self.cfg.model, messages, mock=self.cfg.mock)
        for _ in range(2):
            clean, name, arg = take_tool_call(reply)
            if not name:
                break
            result = self.tools.run(name, arg)
            messages += [
                {"role": "assistant", "content": reply},
                {"role": "system", "content": f"РЕЗУЛЬТАТ ИНСТРУМЕНТА {name}:\n{result}"},
            ]
            reply = chat(self.cfg.base_url, self.cfg.model, messages, mock=self.cfg.mock)
            if not reply:
                reply = result
        self._remember(text, reply)
        return reply

    def stream(self, text: str):
        messages = self._messages(text)
        parts = []
        for piece in stream_chat(self.cfg.base_url, self.cfg.model, messages,
                                 mock=self.cfg.mock):
            parts.append(piece)
            yield piece
        self._remember(text, "".join(parts).strip())

    def _remember(self, text: str, reply: str) -> None:
        self.memory.add("user", text)
        self.memory.add("assistant", reply)



def make_handler(app: ChatApp):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            return

        def _json(self, code: int, payload: dict):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _sse(self, event: dict):
            data = "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
            self.wfile.write(data.encode("utf-8"))
            self.wfile.flush()

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"ok": True, "persona": app.cfg.persona,
                                 "model": app.cfg.model, "mock": app.cfg.mock,
                                 "mood": app.mood.snapshot()})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            if self.path == "/tool":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    data = json.loads(self.rfile.read(length) or b"{}")
                    name = str(data.get("name") or "")
                    arg = str(data.get("arg") or "")
                    self._json(200, {"result": app.tools.run(name, arg)})
                except Exception as e:
                    self._json(500, {"error": str(e)})
                return
            if self.path == "/remember":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    data = json.loads(self.rfile.read(length) or b"{}")
                    text = str(data.get("text") or "").strip()
                    if not text:
                        self._json(400, {"error": "text required"})
                        return
                    app.rag.add(text, source="note")
                    self._json(200, {"ok": True})
                except Exception as e:
                    self._json(500, {"error": str(e)})
                return
            if self.path != "/chat":
                self._json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                data = json.loads(self.rfile.read(length) or b"{}")
                text = str(data.get("message") or "").strip()
                if not text:
                    self._json(400, {"error": "message required"})
                    return
                if data.get("stream"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    try:
                        for piece in app.stream(text):
                            self._sse({"delta": piece})
                        self._sse({"done": True})
                    except ProviderError as e:
                        self._sse({"error": str(e)})
                    return
                self._json(200, {"answer": app.answer(text)})
            except ProviderError as e:
                self._json(502, {"error": str(e)})
            except Exception as e:
                self._json(500, {"error": str(e)})

    return Handler


def serve(cfg: Config, host: str = "127.0.0.1", port: int = 8090) -> None:
    app = ChatApp(cfg)
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    print(f"angela http://{host}:{httpd.server_port} persona={cfg.persona}")
    httpd.serve_forever()
