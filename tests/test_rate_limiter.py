# -*- coding: utf-8 -*-
"""Публичный тест rate limiter: окно и блокировка."""
import asyncio

from modules.rate_limiter import RateLimiter, RateLimitConfig


def test_allows_then_blocks():
    async def run():
        rl = RateLimiter({"command": RateLimitConfig(2, 60, 10)})
        ok1, _ = await rl.check_rate_limit("command", 1)
        ok2, _ = await rl.check_rate_limit("command", 1)
        ok3, info = await rl.check_rate_limit("command", 1)
        assert (ok1, ok2, ok3) == (True, True, False)
        assert info["blocked"] is True

    asyncio.run(run())
