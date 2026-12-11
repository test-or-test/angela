# -*- coding: utf-8 -*-
from pathlib import Path

from angela_public.store import SqliteMemory


def test_sqlite_roundtrip(tmp_path: Path):
    m = SqliteMemory(tmp_path, limit=2)
    m.add("user", "раз")
    m.add("assistant", "два")
    m.add("user", "три")
    m2 = SqliteMemory(tmp_path, limit=2)
    assert [x["content"] for x in m2.messages] == ["два", "три"]


def test_sqlite_migrates_json(tmp_path: Path):
    (tmp_path / "chat.json").write_text(
        '[{"role":"user","content":"старое"}]', encoding="utf-8")
    m = SqliteMemory(tmp_path, limit=10)
    assert m.messages[0]["content"] == "старое"
    assert (tmp_path / "chat.json.migrated").exists()
