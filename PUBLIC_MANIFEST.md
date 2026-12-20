# Public manifest

Статусы:

- `stub` — заглушка, кода нет;
- `ready` — модуль очищен и его можно показывать;
- `later` — после стабилизации.

| Модуль | Статус | Что показывает |
|---|---|---|
| `telegram/` | stub | транспорт, роутер, ответы |
| `telegram/handler_gate` | ready | пауза и приватность |
| `telegram/handler_helpers` | ready | чистые хелперы транспорта |
| `telegram/handler_pre` | ready | приём входящего |
| `telegram/handler_generate` | ready | поток генерации |
| `telegram/handler_finish` | ready | финал ответа |
| `telegram/handler_text` | ready | публичный поток хода |
| `angela_core/persona_helpers` | ready | время, surface-кэш, память |
| `modules/memory` | stub | RAG, эпизоды, дневник |
| `modules/mood` | stub | настроение и отношения |
| `modules/sleep_state` | ready | сон, пробуждение, долг |
| `modules/sleep_quality` | ready | качество сна и утренний тон |
| `modules/nickname_memory` | ready | прозвища по настроению |
| `modules/not_knowing` | ready | право не знать |
| `modules/activity_state` | ready | текущее занятие |
| `modules/address_terms` | ready | обращения и согласие |
| `modules/activity_menu` | ready | меню занятий |
| `modules/intent_gate` | ready | давление vs приписанное |
| `modules/activity_log` | ready | лента событий |
| `modules/novelty` | ready | семантические дубли |
| `modules/history_clean` | ready | фильтр self-priming |
| `modules/state_layer` | ready | единый снимок состояния |
| `modules/decision_engine` | ready | valence и выбор действия |
| `modules/rate_limiter` | ready | окно и блокировка |
| `modules/context_manager` | ready | слоистый контекст |
| `modules/context_assemble` | ready | сборка/бюджет (часть context_manager) |
| `modules/voice_hear` | ready | локальный ASR-адаптер |
| `modules/memory_filters` | ready | гигиена памяти |
| `modules/episodes` | ready | дневные эпизоды |
| `modules/memory_query` | ready | запросы и RAG-интерфейс |
| `modules/rag_store` | ready | публичное ядро RAG |
| `telegram/mood_cube` | ready | математика куба |
| `game/` | later | Fallout bridge, experimental |
| `tools/status_server` | ready | read-only статус, без SSH-пуша |
| `angela_public/social_feedback` | ready | исходы тона и калибровка |
| `angela_public/` | ready | запускаемое CLI v0.4: провайдер, персона, SQLite, HTTP |
| `personas/` | ready | persona pack: промпт, манифест, примеры |
| `tests/` | ready | 84 публичных теста |

## Как снимать заглушку

1. Модуль очищен от личных данных.
2. Есть README и тест.
3. Заменить `stubs/<module>.md` на реальный код.
4. Обновить статус в этой таблице.
