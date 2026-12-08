# -*- coding: utf-8 -*-
"""Статус-сервер собирает снимок и отдаёт его без записи."""
from tools.status_server import status


def test_status_has_core_keys():
    d = status()
    for key in ("brain", "bot", "bridge", "game", "thought", "at"):
        assert key in d
    assert isinstance(d["brain"], bool)
