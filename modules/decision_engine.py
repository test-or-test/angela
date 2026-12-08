# -*- coding: utf-8 -*-
"""Decision layer for Angela's inner life.

The 35B model is the voice, not the self. This module owns the small,
structured decisions that sit beside it:

* valence of an event (0..4) — rules, e5 or rubert;
* appraisal: which drives an event satisfies or frustrates;
* action choice among a closed set of options.

No model is loaded on import. The e5/rubert backends are lazy and optional;
the rules backend is always available, so the bot cannot fail because a
classifier is missing.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, Iterable, Optional

log = logging.getLogger("AngelaLogger.decision_engine")

ROOT = Path(__file__).resolve().parents[1]
E5_MODEL_PATH = Path(os.environ.get(
    "LIFE_E5_MODEL", str(ROOT / "tools" / "experiments" / "e5_logreg.joblib")))
RUBERT_MODEL_PATH = Path(os.environ.get(
    "LIFE_RUBERT_MODEL", str(ROOT / "tools" / "experiments" / "rubert_logreg.joblib")))

_LOVE = ("люблю", "любит", "самое важное", "мой человек", "не брошу",
         "горжусь", "гордится", "ты дома", "как ни с кем")
_PRAISE = ("похвалил", "молодец", "понравил", "красиво", "талант", "лучшее",
           "спасибо", "поддержк", "скучал", "обнял", "защитил", "подарил",
           "верю в", "важн", "рад, что", "хорош", "умн")
_INSULT = ("туп", "убожеств", "заткн", "ненавиж", "никчём", "истерич",
           "надоел", "отстань", "пизд", "бляд", "сука", "дура", "мраз",
           "сжёг", "сжег", "заблокир", "предал", "обесцен", "высмея")
_CRITICISM = ("сырой", "недоделан", "слаб", "скучн", "вторичн", "странн",
              "пресн", "непродуман", "неубедит", "не её уровень", "ну такое",
              "могла бы лучше", "не заметил", "забыл", "опоздал", "перебил")
_NEUTRAL = ("спросил", "рассказал", "скинул", "обсудил", "предложил",
            "написал", "упомянул", "посоветовал", "погода", "процессор",
            "мем", "фильм", "мышк", "плейлист", "доброе утро", "как дела")
_IGNORE = ("не ответил", "игнор", "молчит", "пропал", "не пришёл", "не пришел")
_GAME = ("игра", "fallout", "квест", "бой", "сохран")
_CREATIVE = ("рис", "стих", "песн", "эскиз", "набросок", "творч")


def valence_rules(text: str) -> Dict[str, object]:
    """Cheap and deterministic valence: 0 very unpleasant … 4 very pleasant."""
    low = (text or "").lower()
    value = 2
    if any(w in low for w in _LOVE):
        value = 4
    elif any(w in low for w in _INSULT):
        value = 0
    elif any(w in low for w in _PRAISE):
        value = 3
    elif any(w in low for w in _CRITICISM) or any(w in low for w in _IGNORE):
        value = 1
    elif any(w in low for w in _NEUTRAL):
        value = 2
    return {"value": int(value), "confidence": 0.55, "source": "rules"}


def _deltas_for(value: int, text: str) -> Dict[str, float]:
    if value >= 4:
        deltas = {"competence": 4, "intimacy": 3, "social": 2}
    elif value == 3:
        deltas = {"competence": 2, "social": 2, "intimacy": 1}
    elif value == 1:
        deltas = {"social": -1, "intimacy": -0.5}
    elif value <= 0:
        deltas = {"social": -2.5, "intimacy": -1.5, "competence": -1}
    else:
        # Обычный разговор сам по себе немного насыщает общение.
        # Любопытство двигают только вопросы и темы, а не любое сообщение.
        deltas = {"social": 0.2}
        low = (text or "").lower()
        if any(w in low for w in ("?", "почему", "как ", "что ", "расскаж",
                                  "объясни", "интересн")):
            deltas["curiosity"] = 0.1

    low = (text or "").lower()
    if any(w in low for w in _IGNORE):
        deltas["social"] = deltas.get("social", 0) - 2
    if any(w in low for w in _GAME):
        deltas["play"] = deltas.get("play", 0) + 2
        deltas["competence"] = deltas.get("competence", 0) + 1
    if any(w in low for w in _CREATIVE):
        deltas["creativity"] = deltas.get("creativity", 0) + 2
    return deltas


class DecisionEngine:
    """Rules first, optional classifiers second.

    `backend`: rules | e5 | rubert. A missing model or an import error
    silently falls back to rules; the caller never sees a crash.
    """

    def __init__(self, backend: Optional[str] = None):
        self.backend = (backend or os.environ.get("LIFE_VALENCE_BACKEND", "rules")).lower()
        self._e5 = None
        self._rubert = None

    def valence(self, text: str) -> Dict[str, object]:
        if self.backend == "e5":
            try:
                return self._valence_e5(text)
            except Exception as exc:
                log.warning("e5 valence failed, using rules: %s", exc)
        elif self.backend == "rubert":
            try:
                return self._valence_rubert(text)
            except Exception as exc:
                log.warning("rubert valence failed, using rules: %s", exc)
        return valence_rules(text)

    def appraise(self, text: str) -> Dict[str, object]:
        v = self.valence(text)
        return {
            "valence": int(v["value"]),
            "deltas": _deltas_for(int(v["value"]), text),
            "confidence": float(v.get("confidence", 0.55)),
            "source": str(v.get("source", "rules")),
        }

    def choose_action(self, drives: Dict[str, float], options: Iterable[str],
                      context: Optional[Dict[str, object]] = None) -> str:
        options = list(options)
        if not options:
            raise ValueError("options must not be empty")
        context = context or {}

        if context.get("quiet_hours"):
            for preferred in ("sleep", "wait"):
                if preferred in options:
                    return preferred

        mapping = {
            "reply": "social",
            "proactive": "intimacy",
            "search": "curiosity",
            "draw": "creativity",
            "play": "play",
            "wait": "order",
            "sleep": "order",
            "reading": "curiosity",
            "drawing": "creativity",
            "blog": "creativity",
            "music": "play",
        }
        scores = {opt: 100.0 - float(drives.get(mapping.get(opt, "order"), 50.0))
                  for opt in options}
        if context.get("he_wrote") and "reply" in scores:
            scores["reply"] += 25.0
        if context.get("insult") and "reply" in scores:
            scores["reply"] += 10.0
        if context.get("tired"):
            for opt in ("sleep", "wait"):
                if opt in scores:
                    scores[opt] += 30.0
        # Недосып: меньше инициативы и занятий, больше «подождать».
        debt = float(context.get("sleep_debt") or 0)
        if debt >= 0.6:
            for opt in ("wait", "sleep"):
                if opt in scores:
                    scores[opt] += 25.0 * debt
            for opt in ("proactive", "reading", "drawing", "blog", "music"):
                if opt in scores:
                    scores[opt] -= 20.0 * debt
        return max(options, key=lambda opt: (scores[opt], -options.index(opt)))

    # ── optional backends, loaded only when asked ───────────────────────
    def _load_e5(self):
        if self._e5 is None:
            import joblib
            from sentence_transformers import SentenceTransformer

            bundle = joblib.load(E5_MODEL_PATH)
            model = SentenceTransformer(bundle["model_name"], local_files_only=True)
            self._e5 = (model, bundle["model"], bundle.get("prefix", "passage: "))
        return self._e5

    def _valence_e5(self, text: str) -> Dict[str, object]:
        model, clf, prefix = self._load_e5()
        vec = model.encode([prefix + (text or "")], normalize_embeddings=True)
        proba = clf.predict_proba(vec)[0]
        return {"value": int(proba.argmax()), "confidence": float(proba.max()), "source": "e5"}

    def _load_rubert(self):
        if self._rubert is None:
            import joblib
            import torch
            import torch.nn.functional as F
            from transformers import AutoModel, AutoTokenizer

            bundle = joblib.load(RUBERT_MODEL_PATH)
            tokenizer = AutoTokenizer.from_pretrained(bundle["model_dir"])
            model = AutoModel.from_pretrained(bundle["model_dir"])
            model.eval()
            self._rubert = (model, tokenizer, bundle["model"], F, torch)
        return self._rubert

    def _valence_rubert(self, text: str) -> Dict[str, object]:
        model, tokenizer, clf, F, torch = self._load_rubert()
        inputs = tokenizer([text or ""], padding=True, truncation=True,
                           max_length=128, return_tensors="pt")
        with torch.no_grad():
            out = model(**inputs).last_hidden_state
        mask = inputs["attention_mask"].unsqueeze(-1).float()
        vec = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        vec = F.normalize(vec, p=2, dim=1).cpu().numpy()
        proba = clf.predict_proba(vec)[0]
        return {"value": int(proba.argmax()), "confidence": float(proba.max()), "source": "rubert"}
