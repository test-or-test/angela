# -*- coding: utf-8 -*-
from angela_public.rag import RagStore


class FakeEmbedder:
    def encode(self, texts, query=False):
        out = []
        for t in texts:
            low = t.lower()
            out.append([
                1.0 if ("гитар" in low or "музык" in low) else 0.0,
                1.0 if ("работ" in low or "офис" in low) else 0.0,
                0.1,
            ])
        return out


def test_semantic_finds_other_words(tmp_path):
    rag = RagStore(tmp_path, embedder=FakeEmbedder(), semantic=True)
    rag.add("Люблю ночной город и гитары")
    rag.add("Работаю в офисе")
    hits = rag.search("музыка")
    assert hits and "гитар" in hits[0]["content"]
