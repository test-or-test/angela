# -*- coding: utf-8 -*-
"""Публичный тест чистых хелперов транспорта."""
from telegram.handler_helpers import (
    _is_game_close_request,
    _is_game_meta_question,
    _strip_response_markers,
)


def test_strip_markers():
    assert _strip_response_markers("привет [STICKER:кот]").strip() == "привет"
    assert _strip_response_markers("текст [DRAW:дом]").strip() == "текст"


def test_game_commands():
    assert _is_game_close_request("закрой игру")
    assert not _is_game_close_request("расскажи, как игра")
    assert _is_game_meta_question("как тебе игра?")
    assert not _is_game_meta_question("поиграй")
