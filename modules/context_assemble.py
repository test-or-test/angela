# -*- coding: utf-8 -*-
"""Сборка промпта: отбор блоков, группы, бюджет, дедуп.

Вынесено из `modules/context_manager.py` (06.12.2026).
"""
import logging
import os
import time
from typing import Dict, List, Tuple

from modules.context_manager import (
    BlockKind,
    ContextBlock,
    _GROUP_HEADERS,
    _INNER_TAGS,
    _MEMORY_TAGS,
    _TALK_TAGS,
    _estimate_tokens,
    _tag_group,
)

log = logging.getLogger("context_manager")


class ContextAssembleMixin:
    def assemble(self) -> Tuple[List[dict], dict]:
        """Build the final message list, trimmed to fit the budget.

        Order: STATIC blocks (in insertion order), then DYNAMIC+DELTA sorted
        by priority DESC (so high-priority context is kept when budget is
        tight), then EPHEMERAL (the FOCUS and UI hints that must survive
        front-truncation are added last by the caller; this method just
        appends them as-is at the end).

        Returns (messages, meta). meta has 'tokens_in', 'tokens_total',
        'budget', 'dropped', 'kinds' (count by kind) and 'blocks' (per-tag
        token estimate) — used by /debug_context and CTX: log.
        """
        static = [b for b in self.blocks if b.kind == BlockKind.STATIC]
        delta = [b for b in self.blocks if b.kind == BlockKind.DELTA]
        dynamic = [b for b in self.blocks if b.kind == BlockKind.DYNAMIC]
        ephemeral = [b for b in self.blocks if b.kind == BlockKind.EPHEMERAL]

        # Core mode: stable kernel + style examples + recent + rag only.
        if os.getenv("ANGELA_CORE_MODE", "0") == "1":
            _static_ok = {"core_kernel", "identity_anchor", "privacy_creator",
                          "speech_examples", "presence_mode"}
            _dyn_ok = {"recent", "rag", "session", "turn_reminder",
                       "presence_now", "state_snapshot", "policy"}
            static = [b for b in static if b.tag in _static_ok]
            delta = [b for b in delta if b.tag in _dyn_ok]
            dynamic = [b for b in dynamic if b.tag in _dyn_ok]
            ephemeral = [b for b in ephemeral if b.tag in _dyn_ok]

        # DYNAMIC + DELTA: priority-sorted, kept while we have budget.
        #
        # ПОРЯДОК = стабильные раньше, изменчивые позже (volatility), и только
        # внутри одного уровня изменчивости — по приоритету. Так блок времени
        # (он меняется каждую минуту) уезжает в конец, и кэш префиксов vLLM
        # не обрезается на нём: иначе весь промпт после времени — настроение,
        # история сообщений, мысли, знания, память — пересчитывался заново.
        # Приоритет по-прежнему определяет, ЧТО выбросить при нехватке бюджета.
        # Замер 2026-10-06: блок времени стоял четвёртым среди динамики, до
        # конца промпта оставалось ~2 000–4 000 токенов.
        sortable = sorted(
            dynamic + delta,
            key=lambda b: (b.volatility, -b.priority, b.tag),
        )
        # 🔴 ЧТО ВЫБРАСЫВАЕМ — РЕШАЕТ PRIORITY (21.11.2026). Раньше обрезка шла
        # в порядке volatility, то есть первыми вылетали время/сессия/«ждёт», а
        # не самый неважный блок. Теперь выбираем в порядке приоритета (высокий
        # первым), а выводим всё равно по volatility — кэш префиксов не рвём.
        selection = sorted(
            dynamic + delta,
            key=lambda b: (-b.priority, b.volatility, b.tag),
        )

        kept: List[ContextBlock] = []
        used = 0
        # STATIC first, hard-required (we do NOT drop persona).
        for b in static:
            used += b.token_estimate
            if used > self.budget:
                # This is a hard error — persona alone overflowed the budget.
                # Caller is misconfigured; we keep it anyway and surface it.
                log.error(
                    "CTX: STATIC overflow budget (%d > %d) for user %d — tag=%s",
                    used, self.budget, self.user_id, b.tag,
                )
            kept.append(b)

        kept_tags = {b.tag for b in kept}
        for b in selection:
            t = b.token_estimate
            if used + t > self.budget:
                self._dropped.append((b.tag, t, "budget"))
                continue
            kept_tags.add(b.tag)
            used += t

        # Output order: stable first, volatile last (prefix cache), regardless of
        # the order in which priority selected them.
        kept = [b for b in kept if b.kind == BlockKind.STATIC]
        kept += [b for b in sortable if b.tag in kept_tags and b.kind != BlockKind.STATIC]

        # EPHEMERAL last (the FOCUS / UI hints). We also try to keep them
        # but warn if they push us over the input window (Ollama will
        # front-truncate, not error, so a small over-budget is OK and
        # expected: ephemeral is what we WANT to survive truncation).
        for b in ephemeral:
            t = b.token_estimate
            kept.append(b)
            used += t

        # Collapse consecutive system-role blocks into ONE system message.
        # Ollama /api/chat rejects requests with multiple system messages in a
        # row (HTTP 400). We glue them with `\n\n` so the LLM still sees a
        # single coherent persona + memory block. Other roles (user/assistant)
        # are kept as-is.
        raw_messages: List[dict] = []
        sys_buf: List[str] = []
        sys_tags: List[str] = []
        _prev_group = None
        # Заголовок группы ставим ОДИН раз за сообщение: блоки разных групп могут
        # идти вперемешку (порядок задаёт volatility), и повторять одну и ту же
        # шапку три раза нельзя — это лишние токены и путаница.
        _seen_groups: set = set()
        for b in kept:
            if b.role == "system":
                # 🔴 РАЗДЕЛЕНИЕ ГРУПП — АРХИТЕКТУРНАЯ ПРАВКА (08.11.2026).
                # Раньше ВСЕ блоки склеивались в одну стену `\n\n`.join(), и модель
                # физически не могла отличить «это было в разговоре» от «это мой
                # дневник/стихи/мысли». Отсюда сразу все симптомы, на которые жаловался
                # владелец: пересказывала свои темы вместо ответа, путала игру с
                # разговором, считала, что он был с ней в Fallout, «вспоминала»
                # несуществующее. Правилами это лечилось плохо (промпт распухал).
                # Теперь у каждой группы свой заголовок прямо в контексте.
                _grp = _tag_group(b.tag)
                if _grp and _grp != _prev_group and _grp not in _seen_groups:
                    _hdr = _GROUP_HEADERS.get(_grp)
                    if _hdr:
                        sys_buf.append(_hdr)
                        _seen_groups.add(_grp)
                elif _grp and _grp != _prev_group:
                    # Группа уже была, но блоки идут вперемешку (порядок задаёт
                    # volatility): чтобы блок не прилип к предыдущей группе,
                    # ставим короткую метку вместо полной шапки.
                    _short = {"inner": "[внутреннее]", "talk": "[разговор]",
                              "memory": "[справка]", "game": "[игра]"}.get(_grp)
                    if _short:
                        sys_buf.append(_short)
                _prev_group = _grp or _prev_group
                sys_buf.append(b.content)
                sys_tags.append(b.tag)
                continue
            if sys_buf:
                raw_messages.append({
                    "role": "system",
                    "content": "\n\n".join(sys_buf),
                    "_cm_tags": list(sys_tags),
                })
                sys_buf = []
                sys_tags = []
                _prev_group = None
            raw_messages.append({"role": b.role, "content": b.content})
        if sys_buf:
            raw_messages.append({
                "role": "system",
                "content": "\n\n".join(sys_buf),
                "_cm_tags": list(sys_tags),
            })

        kinds: Dict[str, int] = {}
        per_tag: Dict[str, int] = {}
        for b in kept:
            kinds[b.kind] = kinds.get(b.kind, 0) + 1
            per_tag[b.tag] = b.token_estimate

        meta = {
            "user_id": self.user_id,
            "num_ctx": self.num_ctx,
            "num_predict": self.num_predict,
            "budget": self.budget,
            "tokens_in": used,
            "tokens_total": used + self.num_predict,
            "kinds": kinds,
            "blocks": per_tag,
            "dropped": [
                {"tag": t, "est_tokens": est, "reason": r}
                for (t, est, r) in self._dropped
            ],
        }
        return raw_messages, meta
