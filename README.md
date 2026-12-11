# Angela — public runtime (v0.1)

**LLM-агент с характером, памятью, состоянием и инструментами.**
Публичная, очищенная версия проекта. Полный рабочий рантайм остаётся локально.

> Это не «ещё один чат-бот». Здесь интересна не генерация текста, а слой вокруг
> неё: память, состояние, отношения, инструменты и наблюдаемость.

## Что уже опубликовано

В репозитории 63 `.py`-файла: 20+ модулей, `telegram`-слой, `angela_core` и
`tools/status_server`. Полный список — в [PUBLIC_MANIFEST.md](PUBLIC_MANIFEST.md).

Остальное — заглушки в `stubs/`. Они заменяются по одной, когда модуль очищен.

## Быстрый старт v0.1

Уже есть запускаемое ядро: CLI, провайдер, персона, JSON-память.

```bash
pip install -e .
angela init --base-url http://127.0.0.1:8080/v1 --model local --persona default
```

Появится `angela.toml` (в git не попадает). Дальше:

```bash
angela chat
```

Или через переменные окружения — они главнее файла:

```bash
export ANGELA_BASE_URL=http://127.0.0.1:8080/v1
export ANGELA_MODEL=local
export ANGELA_PERSONA=default
angela chat
```

Команды в чате: `/exit`, `/reset`.

HTTP:

```bash
angela serve --port 8090
```

```bash
curl http://127.0.0.1:8090/health
curl -X POST http://127.0.0.1:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"привет"}'
```

Данные пишутся в `data/angela.db` (SQLite, в git не попадают). Персона — в
`personas/<name>/system_prompt.txt`.

Список персон:

```bash
angela personas
```

Своя персона — папка:

```text
personas/my-name/
  persona.json        имя, описание, язык, голос
  system_prompt.txt   характер
  examples.jsonl      примеры голоса (user/assistant)
```

Затем `ANGELA_PERSONA=my-name`.

## Архитектура

Слои контекста: стабильное ядро → состояние → память → история → напоминание.
Подробнее — [ARCHITECTURE.md](ARCHITECTURE.md), кейс — [PORTFOLIO.md](PORTFOLIO.md).

## Запуск тестов

```bash
python -m pytest tests -q
```

Тесты публичные и не требуют личных данных: профили и состояние подменяются
временными файлами.

## Что здесь намеренно отсутствует

- личные диалоги, имена и досье;
- NSFW-сцены;
- `.env`, токены, SSH-ключи;
- локальные базы, профили и логи;
- `status_push` — в нём инфраструктура и ключ.

## Статус

v0.1: есть запускаемое ядро (CLI + провайдер + персона + JSON-память).
Остальные модули подключаются по одному: `stub → ready`.

## Лицензия

MIT, см. [LICENSE](LICENSE).
