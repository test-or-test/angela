# -*- coding: utf-8 -*-
from angela_public.rag import RagStore


def test_rag_add_search(tmp_path):
    rag = RagStore(tmp_path)
    rag.add("Люблю ночной город и гитары", source="note")
    rag.add("Работаю в офисе", source="note")
    hits = rag.search("гитары")
    assert hits and "гитары" in hits[0]["content"]
    assert "ПАМЯТЬ" in rag.block("гитары")


def test_rag_empty_is_empty(tmp_path):
    assert RagStore(tmp_path).block("ничего") == ""
