# -*- coding: utf-8 -*-
"""HTTP-адаптер v0.1: /health и /chat без внешних зависимостей."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import Config
from .facts import block as facts_block, extract as extract_facts
from .persona import system_with_examples
from .provider import ProviderError, chat
from .store import SqliteMemory


class ChatApp:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.memory = SqliteMemory(cfg.data_dir, limit=cfg.max_history)
        self.base_system = system_with_examples(cfg.persona)

    def answer(self, text: str) -> str:
        for key, value in extract_facts(text).items():
            self.memory.set_fact(key, value, source="user")
        system = self.base_system
        fb = facts_block(self.memory.facts)
        if fb:
            system += "\n\n" + fb
        messages = [{"role": "system", "content": system}, *self.memory.messages,
                    {"role": "user", "content": text}]
        reply = chat(self.cfg.base_url, self.cfg.model, messages, mock=self.cfg.mock)
        self.memory.add("user", text)
        self.memory.add("assistant", reply)
        return reply


def make_handler(app: ChatApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def _json(self, code: int, payload: dict):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"ok": True, "persona": app.cfg.persona,
                                 "model": app.cfg.model, "mock": app.cfg.mock})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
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
