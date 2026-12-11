# -*- coding: utf-8 -*-
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from angela_public.config import Config
from angela_public.server import ChatApp, make_handler
from angela_public.cli import run_chat


def test_cli_stream_mock(tmp_path, monkeypatch, capsys):
    cfg = Config("http://example/v1", "fake", "default", tmp_path, mock=True)
    answers = iter(["привет", "/exit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    assert run_chat(cfg, stream=True) == 0
    out = capsys.readouterr().out
    assert "mock" in out.lower()


def test_http_sse(tmp_path):
    app = ChatApp(Config("http://example/v1", "fake", "default", tmp_path, mock=True))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        body = json.dumps({"message": "привет", "stream": True}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{httpd.server_port}/chat", data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            text = r.read().decode("utf-8")
        assert "data:" in text
        assert '"done": true' in text
    finally:
        httpd.shutdown()
