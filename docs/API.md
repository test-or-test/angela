# API v0.1

Base URL: `http://127.0.0.1:8090`

## GET /health

```bash
curl http://127.0.0.1:8090/health
```

```json
{"ok": true, "persona": "default", "model": "local", "mock": false}
```

## POST /chat

Обычный ответ.

```bash
curl -X POST http://127.0.0.1:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"привет"}'
```

```json
{"answer":"..."}
```

## POST /remember

Сохранить заметку в RAG.

```bash
curl -X POST http://127.0.0.1:8090/remember \
  -H "Content-Type: application/json" \
  -d '{"text":"Люблю ночной город и гитары"}'
```

```json
{"ok": true}
```

## POST /chat (stream)

```bash
curl -N -X POST http://127.0.0.1:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"привет","stream":true}'
```

Ответ — SSE:

```text
data: {"delta": "При"}
data: {"delta": "вет"}
data: {"done": true}
```

Ошибка провайдера:

```text
data: {"error": "provider unavailable: ..."}
```

## Ошибки

| Код | Когда |
|---|---|
| 400 | пустой `message` |
| 404 | неизвестный путь |
| 502 | провайдер недоступен |
| 500 | внутренняя ошибка |

## Границы

- один процесс, без очередей;
- память — SQLite-история, факты и FTS5-заметки;
- стриминг зависит от провайдера: он должен поддерживать OpenAI SSE;
- `mock: true` не вызывает модель и не требует сети.
