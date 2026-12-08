# -*- coding: utf-8 -*-
"""Публичный тест RAG-ядра: запись и FTS-поиск."""
from modules.rag_store import RAGStore


def test_add_and_search(tmp_path):
    store = RAGStore(tmp_path / "rag.db")
    store.add("facts", "любит кофе по утрам", {"user": "test"})
    store.add("facts", "играет в Fallout 2", {})
    rows = store.search("кофе", "facts", limit=5)
    assert rows
    assert "кофе" in rows[0]["content"]
    assert store.search('кофе " OR', "facts", limit=5) == []
    store.close()
