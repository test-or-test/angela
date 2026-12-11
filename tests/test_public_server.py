# -*- coding: utf-8 -*-
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from angela_public.config import Config
from angela_public.server import ChatApp, make_handler


def test_http_health_and_chat(tmp_path, monkeypatch):
    import angela_public.server as server_mod

    monkeypatch.setattr(server_mod, "chat", lambda *a, **k: "ответ")
    app = ChatApp(Config("http://example/v1", "fake", "default", tmp_path))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{httpd.server_port}"
    try:
        with urllib.request.urlopen(base + "/health", timeout=5) as r:
            assert json.loads(r.read())["ok"] is True
        body = json.dumps({"message": "привет"}).encode()
        req = urllib.request.Request(base + "/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert json.loads(r.read())["answer"] == "ответ"
    finally:
        httpd.shutdown()
