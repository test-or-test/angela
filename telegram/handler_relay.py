# -*- coding: utf-8 -*-
"""Публичный relay: маркеров нет — ничего не делаем."""
from __future__ import annotations


async def handle_relay_marker(event, user_id, clean):
    return False
