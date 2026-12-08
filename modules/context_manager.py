# modules/context_manager.py
"""Centralized context assembly for Angela.

Designed for large-context Ollama models (Qwen3.8 262K, 100K effective). Replaces
the ad-hoc `system_parts.append(...)` chain in `telegram/responses.py` with a
typed, hashed, budget-aware block registry.

Design (see status.md, "Qwen3.8-27B ContextManager plan"):

* STATIC  — persona, anti-hallucination rules, FOCUS, sticker/relay format.
            Injected EVERY turn, hashed, reused if unchanged.
* DYNAMIC — per-turn derivations: time, weather, mood, recent (3h/6msg),
            short-context blocks. Hashed. Skipped if hash unchanged since
            last call (DEDUP).
* DELTA   — heavy memory blocks (working memory, relationships, big five,
            curiosity, attachment, motivation). Injected ONLY when memory
            is dirty (reuses existing memory_dirty.MEMORY_DELTA flag).
* EPHEMERAL — UI/instructions: STICKER hint, RELAY hint, ANTI-hallucination
            tail. Injected every turn but at the END so they survive
            front-truncation (same trick the current code uses with the
            "=== КТО ТЫ ===" anchor).

Budget: total estimated tokens must not exceed `NUM_CTX - num_predict - safety`.
DYNAMIC blocks are sorted by priority DESC and trimmed first; STATIC/EQUIPMENT
are never trimmed. Final `ct_log()` emits a one-line "CTX:" composition summary
that's easy to grep in logs.

The module is intentionally a thin wrapper: it does NOT fetch the actual block
content (that's the caller's job — too many side-effects to centralize). It
just tracks (tag, role, content, version_hash, priority, kind) and at the end
returns the final list of message dicts ready to send to LLM.
"""

import hashlib
import json
import logging
import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple

log = logging.getLogger("context_manager")

# Rough Russian-friendly token estimator: 1 token ≈ 3.5 chars for Cyrillic,
# 4 chars for Latin. Good enough for budget bookkeeping; Ollama counts real
# tokens on its end (we don't try to mimic the BPE).
_CYRILLIC_RATIO = 1.0 / 3.5
_LATIN_RATIO = 1.0 / 4.0

#: tag-dedup cache shared across per-turn ContextManager instances.
_GLOBAL_DEDUP: dict[tuple[int, str], tuple[str, float]] = {}


def reset_dedup_cache() -> None:
    """For tests and explicit resets; production lets windows expire naturally."""
    _GLOBAL_DEDUP.clear()


def _rough_estimate(text: str) -> int:
    if not text:
        return 0
    cyr = sum(1 for c in text if ("\u0400" <= c <= "\u04ff"))
    lat = len(text) - cyr
    return int(cyr * _CYRILLIC_RATIO + lat * _LATIN_RATIO) + 1


def _estimate_tokens(text: str) -> int:
    """Сколько токенов займёт блок.

    ИСПРАВЛЕНО 2026-10-04. Раньше считалось только приблизительно (3.5 символа
    на кириллицу), и это НЕДООЦЕНИВАЛО реальный размер промпта примерно на 16%:
    блоки весили 18 131 токен, а оценка давала ~15 250. Из-за расхождения
    бюджет сходился на бумаге, но живой запрос уходил за окно модели, и vLLM
    отвечал HTTP 400 («maximum context length is 32768»).

    Теперь берём точный счёт у самого движка (vLLM /tokenize, с кэшем по хешу
    текста). Если движок недоступен — откатываемся на прежнюю оценку, чтобы
    сборка промпта никогда не падала из-за недоступного сервиса.
    """
    if not text:
        return 0
    try:
        from modules.llm import count_tokens
        return count_tokens(text)
    except Exception:
        return _rough_estimate(text)


# Priorities: higher = keep longer. Used to sort/trim DYNAMIC under budget.
P_PERSONA = 100
P_ANTI_HALLUC = 95
P_FOCUS = 90
P_UI_HINTS = 85
P_PRIVACY = 80
P_TIME = 70
P_MOOD = 65
P_WEATHER = 50
P_RECENT = 92
P_THOUGHTS = 55
P_STYLE = 50
P_RAG = 50
P_LTM = 45
P_CREATIVE = 35
P_NEWS = 30
P_STICKERS = 25
P_DELTA_LIGHT = 40
P_DELTA_HEAVY = 20
P_MISC = 10


class BlockKind:
    STATIC = "STATIC"
    DYNAMIC = "DYNAMIC"
    DELTA = "DELTA"
    EPHEMERAL = "EPHEMERAL"


@dataclass
class ContextBlock:
    tag: str                       # short id, used in logs and hash cache
    kind: str                      # one of BlockKind.*
    role: str                      # "system" / "user" / "assistant"
    content: str
    priority: int = P_MISC
    version: str = ""              # source identifier (file path, fn name, ...)
    #: Насколько блок «изменчив»: 0 — стабильный, 100 — меняется каждую минуту
    #: (например, текущее время). Влияет ТОЛЬКО на порядок в промпте, не на
    #: отбрасывание при нехватке бюджета (там решает `priority`). Смысл —
    #: кэш префиксов vLLM: всё, что стоит ПОСЛЕ изменчивого блока, движок
    #: пересчитывает на каждом запросе, поэтому изменчивое уходит в конец.
    volatility: int = 0
    _hash: str = field(default="", init=False, repr=False)

    def __post_init__(self):
        self._hash = hashlib.sha1(
            f"{self.tag}|{self.kind}|{self.version}|{self.content}".encode("utf-8", errors="replace")
        ).hexdigest()[:16]

    @property
    def token_estimate(self) -> int:
        return _estimate_tokens(self.content)

    def to_message(self) -> dict:
        return {"role": self.role, "content": self.content}


#: 🔴 ГРУППЫ БЛОКОВ (08.11.2026). Зачем это здесь, а не правилами в промпте:
#: раньше ВСЕ системные блоки склеивались в одну стену через `\n\n`, и модель
#: не могла отличить РАЗГОВОР (то, что реально было в чате) от СВОЕГО
#: ВНУТРЕННЕГО МИРА (дневник, стихи, мысли, интересы). Из этого выросли все
#: жалобы владельца разом: «перечислила свои темы вместо ответа», «помню, что
#: говорила про муравьёв» (говорила в игре), «мы с тобой зашли в здание»
#: (играла одна), «бред, будто я у неё в голове». Одно разделение контекста
#: снимает целый класс ошибок — и промпт не надо распухать запретами.
_TALK_TAGS = frozenset({"recent"})

_INNER_TAGS = frozenset({
    "interests", "thoughts", "diary", "creative_diary", "poetry", "last_song",
    "discoveries_fresh", "autobiography", "narrative_self", "core_jspace",
    "emo_adapt", "areas", "reasoning", "palace", "emotional_memory", "dream",
    "curiosity", "impulse", "goals", "motivation", "big_five", "cognitive_state",
    "notebook", "habits", "weather", "news",
})

_MEMORY_TAGS = frozenset({
    "rag", "other_people", "relationships", "grudge", "attachment", "wm_stm",
    "language_profile", "address_forms",
})

_GROUP_HEADERS = {
    "inner": (
        "=== ТВОЙ ВНУТРЕННИЙ МИР (это НЕ разговор) ===\n"
        "Ниже — твои стихи, мысли, дневник, интересы, настроение. С ним этого НЕ обсуждали. "
        "Не пересказывай это списком и не считай разговором: достаёшь, только если он сам "
        "спросил про творчество или твои дела."
    ),
    "talk": (
        "=== РАЗГОВОР ПРЯМО СЕЙЧАС ===\n"
        "Это то, что реально было в чате между вами. Отвечай на это."
    ),
    "memory": (
        "=== ЧТО ТЫ ПОМНИШЬ О НЁМ И О СЕБЕ ===\n"
        "Справка. Не зачитывай её списком — бери то, что нужно для ответа."
    ),
    "game": (
        "=== ТВОЯ ИГРА (это было без него) ===\n"
        "Ты играла одна, он только читал твои рассказы в чате."
    ),
}


def _tag_group(tag: str) -> str | None:
    """К какой группе относится блок контекста (или None — обычный)."""
    if tag in _TALK_TAGS:
        return "talk"
    if tag in _INNER_TAGS:
        return "inner"
    if tag in _MEMORY_TAGS:
        return "memory"
    if tag in ("rpg_world", "bridge"):
        return "game"
    return None


from modules.context_assemble import ContextAssembleMixin


class ContextManager(ContextAssembleMixin):
    """Per-turn context builder. Not thread-safe; build one per request."""

    def __init__(self, user_id: int, num_ctx: int, num_predict: int = 2048,
                 safety_margin: int = 512):
        self.user_id = user_id
        self.num_ctx = int(num_ctx)
        self.num_predict = int(num_predict)
        # Budget for the input side. num_predict + safety + a small constant
        # for chat-template overhead stays untouched.
        self.budget = max(1024, self.num_ctx - self.num_predict - safety_margin)
        self.blocks: List[ContextBlock] = []
        # Per-user dedup cache: tag -> (hash, timestamp). If the same content
        # was assembled last turn and no relevant time has passed, we drop it
        # (caller still re-fetches; the cache just tells us to skip emission).
        self._dedup: Dict[str, Tuple[str, float]] = {}
        self._dropped: List[Tuple[str, int, str]] = []  # (tag, est_tokens, reason)

    # --- construction ----------------------------------------------------

    def drop(self, tag: str) -> bool:
        """Убрать блок по тегу (для переходников).

        Зачем: полные блоки «внутреннего» (пятёрка, интересы, дневник,
        песня…) нужны только когда спросили про них прямо. В остальных
        случаях вместо них идёт одна фраза (`modules/block_adapters.py`),
        и полный блок надо убрать из уже собранного списка.
        """
        before = len(self.blocks)
        self.blocks = [b for b in self.blocks if b.tag != tag]
        return len(self.blocks) != before

    def add(self, tag: str, kind: str, content: str, role: str = "system",
            priority: int = P_MISC, version: str = "",
            dedup_window: float = 0.0, volatility: int = 0) -> bool:
        """Add a block. Returns False if it was deduplicated away.

        dedup_window > 0 enables hash-based dedup: identical (tag, content)
        within `dedup_window` seconds is dropped to keep the prompt stable
        across many small turns (cheaper for KV-cache and avoids surfacing
        the same impulse/thought every turn, same intent as
        telegram.responses._surface_once).

        volatility (0..100) задаёт ПОРЯДОК: стабильные блоки идут раньше,
        изменчивые — позже, чтобы кэш префиксов vLLM не обрезался на блоке,
        который меняется каждую минуту.
        """
        if not content:
            return False
        if not isinstance(content, str):
            content = str(content)
        block = ContextBlock(
            tag=tag, kind=kind, role=role, content=content,
            priority=priority, version=version, volatility=volatility,
        )
        if dedup_window > 0:
            # 🔴 КЭШ МЕЖДУ ХОДАМИ (21.11.2026). ContextManager создаётся заново
            # каждый ответ, поэтому self._dedup всегда пуст и dedup_window был
            # мёртв: мысли/песня/поэзия шли каждый ход. Держим кэш на модуле.
            key = (self.user_id, tag)
            prev = _GLOBAL_DEDUP.get(key)
            now = time.time()
            if prev and prev[0] == block._hash and (now - prev[1]) < dedup_window:
                self._dropped.append((tag, block.token_estimate, "dedup"))
                return False
            _GLOBAL_DEDUP[key] = (block._hash, now)
            if len(_GLOBAL_DEDUP) > 1024:
                _GLOBAL_DEDUP.clear()
        self.blocks.append(block)
        return True

    # --- assembly --------------------------------------------------------


    # --- diagnostics -----------------------------------------------------

    def log_composition(self, meta: dict, logger: Optional[logging.Logger] = None) -> None:
        """Emit a single 'CTX:' log line for grep-ability."""
        lg = logger or log
        kinds_str = ",".join(f"{k}={v}" for k, v in sorted(meta["kinds"].items()))
        dropped_str = ",".join(
            f"{d['tag']}({d['est_tokens']},{d['reason']})" for d in meta["dropped"]
        ) or "-"
        # Top-5 biggest blocks
        top = sorted(meta["blocks"].items(), key=lambda kv: -kv[1])[:5]
        top_str = ",".join(f"{tag}~{est}" for tag, est in top)
        lg.info(
            "CTX: user=%d ctx=%d budget=%d in=%d/%d kinds=[%s] top=[%s] dropped=[%s]",
            meta["user_id"], meta["num_ctx"], meta["budget"],
            meta["tokens_in"], meta["tokens_total"],
            kinds_str, top_str, dropped_str,
        )


# ---------------------------------------------------------------------------
# Snapshot / replay (append-only history, used by /debug_context + future
# "what did I see last turn" tooling).
# ---------------------------------------------------------------------------

_SNAPSHOT_PATH = os.path.join(
    os.environ.get("ANGELA_DATA_DIR", "."),
    "context_snapshots.jsonl",
)
_SNAPSHOT_LOCK = threading.Lock()


def _ensure_parent(path: str) -> None:
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        try:
            os.makedirs(parent, exist_ok=True)
        except Exception:
            pass


def save_snapshot(user_id: int, meta: dict, user_text: str, max_lines: int = 200) -> None:
    """Append one JSON line per turn. Bounded by max_lines (truncate from top).

    Used to answer "what was in the context last time / a few turns ago"
    without recomputing the whole assembly. Append-only by design — older
    entries are never rewritten in place, only truncated when the file
    gets too big.
    """
    line = {
        "ts": time.time(),
        "user_id": user_id,
        "tokens_in": meta.get("tokens_in"),
        "budget": meta.get("budget"),
        "num_ctx": meta.get("num_ctx"),
        "kinds": meta.get("kinds"),
        "blocks": meta.get("blocks"),
        "dropped": meta.get("dropped"),
        "user_text": (user_text or "")[:200],
    }
    try:
        _ensure_parent(_SNAPSHOT_PATH)
        with _SNAPSHOT_LOCK:
            with open(_SNAPSHOT_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
            # Truncate if file got big. Atomic replace so a concurrent reader
            # never sees a half-written file.
            try:
                with open(_SNAPSHOT_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                if len(lines) > max_lines:
                    keep = lines[-max_lines:]
                    tmp = _SNAPSHOT_PATH + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        f.writelines(keep)
                    os.replace(tmp, _SNAPSHOT_PATH)
            except Exception:
                pass
    except Exception as e:
        log.debug("save_snapshot failed: %s", e)


def load_snapshots(user_id: Optional[int] = None, limit: int = 20) -> List[dict]:
    if not os.path.exists(_SNAPSHOT_PATH):
        return []
    out: List[dict] = []
    try:
        with open(_SNAPSHOT_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if user_id is None or rec.get("user_id") == user_id:
                    out.append(rec)
    except Exception as e:
        log.debug("load_snapshots failed: %s", e)
    return out[-limit:]


def reset_snapshots() -> None:
    try:
        if os.path.exists(_SNAPSHOT_PATH):
            os.remove(_SNAPSHOT_PATH)
    except Exception:
        pass
