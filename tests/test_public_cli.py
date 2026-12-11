# -*- coding: utf-8 -*-
from pathlib import Path

from angela_public import cli
from angela_public.config import Config
from angela_public.memory import JsonMemory


def test_config_defaults(monkeypatch):
    monkeypatch.delenv("ANGELA_BASE_URL", raising=False)
    cfg = Config.from_env()
    assert cfg.base_url == "http://127.0.0.1:8080/v1"
    assert cfg.persona


def test_memory_roundtrip(tmp_path: Path):
    m = JsonMemory(tmp_path, limit=2)
    m.add("user", "раз")
    m.add("assistant", "два")
    m.add("user", "три")
    m2 = JsonMemory(tmp_path, limit=2)
    assert [x["content"] for x in m2.messages] == ["два", "три"]


def test_chat_loop_with_fake_provider(tmp_path, monkeypatch, capsys):
    cfg = Config("http://example/v1", "fake", "default", tmp_path)
    answers = iter(["привет", "/exit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    monkeypatch.setattr(cli, "chat", lambda *a, **k: "ответ")
    assert cli.run_chat(cfg) == 0
    out = capsys.readouterr().out
    assert "ответ" in out
