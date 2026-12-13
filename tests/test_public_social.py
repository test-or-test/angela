# -*- coding: utf-8 -*-
from angela_public.social import SocialState


def test_social_state_default_and_manual(tmp_path):
    s = SocialState(tmp_path)
    assert s.get("u")["state"] == "нейтрально"
    s.set("u", "грусть", "жалоба")
    assert s.get("u")["state"] == "грусть"
    block = s.block("u")
    assert "грусть" in block
    assert "Не груби" in block


def test_social_observe_with_fake(monkeypatch, tmp_path):
    import angela_public.social as mod
    monkeypatch.setattr(
        mod, "chat",
        lambda *a, **k: "СОСТОЯНИЕ: усталость\nНАМЕРЕНИЕ: делится_днём",
    )
    s = SocialState(tmp_path)
    got = s.observe("u", "я устал", "http://x", "m")
    assert got["state"] == "усталость"
    assert got["intent"] == "делится_днём"
