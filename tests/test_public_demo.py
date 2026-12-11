# -*- coding: utf-8 -*-
from angela_public.demo import seed
from angela_public.store import SqliteMemory


def test_demo_seed(tmp_path):
    seed(tmp_path)
    m = SqliteMemory(tmp_path)
    assert m.messages
    assert any(f["source"] == "demo" for f in m.facts)
    assert all(f["value"] for f in m.facts)
