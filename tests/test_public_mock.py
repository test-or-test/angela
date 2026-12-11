# -*- coding: utf-8 -*-
from angela_public.provider import chat


def test_mock_provider_does_not_need_network():
    out = chat("http://127.0.0.1:1/v1", "x",
               [{"role": "user", "content": "привет"}], mock=True)
    assert "mock" in out.lower()
    assert "привет" in out
