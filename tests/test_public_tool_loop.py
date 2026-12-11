# -*- coding: utf-8 -*-
from angela_public.config import Config
from angela_public.server import ChatApp


def test_tool_loop_executes_and_answers(tmp_path, monkeypatch):
    import angela_public.server as server_mod
    calls = iter(["[TOOL:time]", "Сейчас день."])
    monkeypatch.setattr(server_mod, "chat", lambda *a, **k: next(calls))
    app = ChatApp(Config("http://example/v1", "fake", "default", tmp_path))
    assert app.answer("сколько времени?") == "Сейчас день."
