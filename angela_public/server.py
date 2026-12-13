# -*- coding: utf-8 -*-
"""HTTP-адаптер v0.2: изоляция по user_id, токен, /chat /remember /tool."""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import Config
from .facts import block as facts_block, extract as extract_facts
from .mood import Mood
from .persona import system_with_examples
from .provider import ProviderError, chat, stream_chat
from .rag import RagStore
from .store import SqliteMemory
from .social import SocialState
from .tools import ToolBox, take_tool_call, strip_markers


@dataclass
class _UserState:
    uid: str
    data_dir: Path
    memory: SqliteMemory
    mood: Mood
    rag: RagStore
    tools: ToolBox
    social: SocialState
    lock: threading.Lock = field(default_factory=threading.Lock)


def _safe_uid(user_id) -> str:
    uid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(user_id or "local"))[:64]
    return uid or "local"


class ChatApp:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.base_system = system_with_examples(cfg.persona)
        self._states: dict[str, _UserState] = {}
        self._states_lock = threading.Lock()
        self._default = self.state("local")

    def state(self, user_id="local") -> _UserState:
        uid = _safe_uid(user_id)
        with self._states_lock:
            if uid not in self._states:
                data_dir = (Path(self.cfg.data_dir) if uid == "local"
                            else Path(self.cfg.data_dir) / "users" / uid)
                memory = SqliteMemory(data_dir, limit=self.cfg.max_history)
                rag = RagStore(data_dir)
                self._states[uid] = _UserState(
                    uid=uid,
                    data_dir=data_dir,
                    memory=memory,
                    mood=Mood.load(memory),
                    rag=rag,
                    tools=ToolBox(rag),
                    social=SocialState(data_dir),
                )
            return self._states[uid]

    # Backward-compatible accessors for the local/default user.
    @property
    def memory(self):
        return self._default.memory

    @property
    def mood(self):
        return self._default.mood

    @property
    def rag(self):
        return self._default.rag

    @property
    def tools(self):
        return self._default.tools

    def _messages(self, text: str, st: _UserState) -> list[dict]:
        for key, value in extract_facts(text).items():
            st.memory.set_fact(key, value, source="user")
        st.mood.observe(text)
        system = self.base_system
        sb = st.social.block(st.uid)
        if sb:
            system += "\n\n" + sb
        fb = facts_block(st.memory.facts)
        if fb:
            system += "\n\n" + fb
        rb = st.rag.block(text)
        if rb:
            system += "\n\n" + rb
        system += "\n\n" + st.mood.block()
        system += "\n\n" + st.tools.prompt_block()
        return [{"role": "system", "content": system}, *st.memory.messages,
                {"role": "user", "content": text}]

    def answer(self, text: str, user_id="local") -> str:
        st = self.state(user_id)
        with st.lock:
            st.social.observe(user_id, text, self.cfg.base_url,
                              self.cfg.model, mock=self.cfg.mock)
            messages = self._messages(text, st)
            reply = chat(self.cfg.base_url, self.cfg.model, messages, mock=self.cfg.mock)
            for _ in range(2):
                _clean, name, arg = take_tool_call(reply)
                if not name:
                    break
                result = st.tools.run(name, arg)
                messages += [
                    {"role": "assistant", "content": reply},
                    {"role": "system", "content": f"РЕЗУЛЬТАТ ИНСТРУМЕНТА {name}:\n{result}"},
                ]
                reply = chat(self.cfg.base_url, self.cfg.model, messages, mock=self.cfg.mock)
                if not reply:
                    reply = result
            self._remember(text, reply, st)
            return reply

    def stream(self, text: str, user_id="local"):
        st = self.state(user_id)
        with st.lock:
            st.social.observe(user_id, text, self.cfg.base_url,
                              self.cfg.model, mock=self.cfg.mock)
            messages = self._messages(text, st)
            parts = []
            for piece in stream_chat(self.cfg.base_url, self.cfg.model, messages,
                                     mock=self.cfg.mock):
                safe = strip_markers(piece)
                if safe:
                    parts.append(safe)
                    yield safe
            self._remember(text, "".join(parts).strip(), st)

    def remember(self, user_id, text: str) -> None:
        self.state(user_id).rag.add(text, source="note")

    def tool(self, user_id, name: str, arg: str = "") -> str:
        return self.state(user_id).tools.run(name, arg)

    def _remember(self, text: str, reply: str, st: _UserState) -> None:
        st.memory.add("user", text)
        st.memory.add("assistant", reply)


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

        def _authorized(self) -> bool:
            token = app.cfg.http_token
            if not token:
                return True
            return self.headers.get("Authorization", "") == f"Bearer {token}"

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > app.cfg.max_body:
                raise ValueError("body too large")
            return json.loads(self.rfile.read(length) or b"{}")

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"ok": True, "persona": app.cfg.persona,
                                 "model": app.cfg.model, "mock": app.cfg.mock,
                                 "mood": app.mood.snapshot(),
                                 "users": len(app._states)})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            if not self._authorized():
                self._json(401, {"error": "unauthorized"})
                return
            try:
                if self.path == "/tool":
                    data = self._body()
                    self._json(200, {"result": app.tool(
                        data.get("user_id", "local"),
                        str(data.get("name") or ""),
                        str(data.get("arg") or ""),
                    )})
                    return
                if self.path == "/remember":
                    data = self._body()
                    text = str(data.get("text") or "").strip()
                    if not text:
                        self._json(400, {"error": "text required"})
                        return
                    app.remember(data.get("user_id", "local"), text)
                    self._json(200, {"ok": True})
                    return
                if self.path != "/chat":
                    self._json(404, {"error": "not found"})
                    return
                data = self._body()
                text = str(data.get("message") or "").strip()
                user_id = data.get("user_id", "local")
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
                        for piece in app.stream(text, user_id=user_id):
                            self._sse({"delta": piece})
                        self._sse({"done": True})
                    except ProviderError as e:
                        self._sse({"error": str(e)})
                    return
                self._json(200, {"answer": app.answer(text, user_id=user_id)})
            except ValueError as e:
                self._json(413 if "large" in str(e) else 400, {"error": str(e)})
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
