# -*- coding: utf-8 -*-
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from angela_public.config import Config
from angela_public.server import ChatApp, make_handler


def test_users_are_isolated(tmp_path):
    app = ChatApp(Config("http://example/v1", "fake", "default", tmp_path, mock=True))
    app.answer("Меня зовут Алекс", user_id="100")
    app.answer("Меня зовут Борис", user_id="200")
    assert app.state("100").memory.facts[0]["value"] == "Алекс"
    assert app.state("200").memory.facts[0]["value"] == "Борис"
    assert app.state("100").data_dir != app.state("200").data_dir


def test_http_token_required(tmp_path, monkeypatch):
    import angela_public.server as server_mod
    monkeypatch.setattr(server_mod, "chat", lambda *a, **k: "ok")
    cfg = Config("http://example/v1", "fake", "default", tmp_path,
                 mock=True, http_token="secret")
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ChatApp(cfg)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_port}"
    body = json.dumps({"message": "привет"}).encode()
    try:
        try:
            urllib.request.urlopen(urllib.request.Request(
                base + "/chat", data=body,
                headers={"Content-Type": "application/json"}), timeout=5)
            assert False, "must be 401"
        except urllib.error.HTTPError as e:
            assert e.code == 401
        req = urllib.request.Request(
            base + "/chat", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer secret"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read())["answer"] == "ok"
    finally:
        httpd.shutdown()
