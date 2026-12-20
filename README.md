# Angela — persona runtime

[![tests](https://github.com/test-or-test/angela/actions/workflows/tests.yml/badge.svg)](https://github.com/test-or-test/angela/actions/workflows/tests.yml)

**LLM-агент с характером, памятью и собственным голосом.**
Не «ещё один чат-бот»: интересен слой вокруг модели — персона, состояние,
память, контекст и наблюдаемость.

> Публичная, очищенная версия проекта. Рабочий рантайм с личными данными
> остаётся локально; здесь — код, который можно запустить.

![Angela — persona runtime](docs/angela-cover.png)

## Что это

Агент, у которого есть:

- **характер** — не системный ассистент, а персона со своим тоном;
- **память** — SQLite-история между запусками;
- **persona pack** — промпт, примеры голоса и манифест в одной папке;
- **провайдер** — любой OpenAI-совместимый сервер (llama.cpp, vLLM, облако);
- **транспорт** — CLI и HTTP, без обязательного Telegram;
- **наблюдаемость** — тесты, логи, явные границы.

## Возможности (Features)

### Core — есть в v0.4

- CLI-диалог и HTTP API (`/health`, `/chat`);
- стриминг в CLI и SSE `/chat`;
- любой OpenAI-совместимый провайдер;
- mock-режим без модели;
- SQLite-память между запусками;
- изоляция состояния по `user_id`;
- социальный слой: состояние человека, намерение и обратная связь тона;
- качество сна и утренний тон;
- простые факты о человеке;
- RAG-заметки на FTS5;
- опциональный семантический RAG (e5);
- Telegram-адаптер через Bot API;
- простые инструменты (`time`, `remember`, `search`);
- куб настроения (оси в SQLite);
- persona pack: промпт, манифест, примеры голоса;
- `angela.toml` + `angela init`;
- 84 публичных теста.

Это можно запустить из этого репозитория.

### Extensions — архитектурно поддержаны, но не в публичном релизе

- семантический RAG и эпизоды (сейчас только FTS5-заметки);
- TTS/STT и голосовой контур;
- полное состояние, отношения и обида;
- инструменты вроде игры, музыки и умного дома.

Архитектура проекта поддерживает их добавление, и в авторской сборке они
протестированы. Но в публичный релиз они **пока не включены**: здесь нет
готовых адаптеров «из коробки», только точки расширения и очищенные
интерфейсы. Не ожидай, что `pip install` даст полный голосовой Telegram-рантайм.

## Быстрый старт

```bash
git clone https://github.com/test-or-test/angela.git
cd angela
pip install -e .

angela init --base-url http://127.0.0.1:8080/v1 --model local --persona default
angela chat
```

Зависимостей рантайма нет — только Python 3.11+. Для тестов:

```bash
pip install -r requirements-dev.txt
```

`angela init` создаёт `angela.toml`:

```toml
base_url = "http://127.0.0.1:8080/v1"
model = "local"
persona = "default"
data_dir = "data"
max_history = 40
```

Переменные окружения главнее файла:

```bash
ANGELA_BASE_URL=http://127.0.0.1:8080/v1 \
ANGELA_MODEL=local \
ANGELA_PERSONA=default \
angela chat
```

Команды в чате: `/exit`, `/reset`.

Потоковый ответ:

```bash
angela --mock chat --stream
```

Без модели, для проверки сборки:

```bash
angela --mock chat
```

`--mock` не вызывает LLM: отвечает заглушка, но память, факты и промпт
работают по-настоящему.

Демо-профиль:

```bash
angela init --demo
```

Создаёт `data/demo/` с вымышленным пользователем. Что и где создаётся —
[docs/RUNTIME_FILES.md](docs/RUNTIME_FILES.md).

## Факты и состояние

Из его реплик сохраняются простые факты:

```text
«Меня зовут Алекс» → name=Алекс
«Я люблю панк»    → likes=панк
«Запомни: ...»    → note=...
```

Они лежат в SQLite и подмешиваются в системный промпт как «из его слов».
Никаких выдуманных фактов: только то, что он сказал.

Память-заметки:

```bash
/remember Люблю ночной город и гитары
/search гитары
```

Это FTS5-поиск по заметкам, без эмбеддингов. В промпт идут только найденные
заметки, с пометкой «из памяти».

Семантический поиск — опционально:

```bash
pip install -r requirements-semantic.txt
export ANGELA_SEMANTIC=1
```

Тогда используется `intfloat/multilingual-e5-small` и векторный поиск.
Без этого флага остаётся FTS5, без тяжёлых зависимостей.

Куб настроения хранит оси `valence/arousal/dominance/curiosity/conscience/trust/intimacy`
в той же SQLite. Он идёт в промпт как **её состояние**, а не как факт о человеке.

## Инструменты

Простые инструменты на текстовом протоколе:

```text
[TOOL:time]
[TOOL:remember текст]
[TOOL:search запрос]
```

CLI:

```bash
/tool time
/tool search гитары
```

HTTP:

```bash
curl -X POST http://127.0.0.1:8090/tool \
  -H "Content-Type: application/json" \
  -d '{"name":"time"}'
```

Модель может вызвать инструмент сама, если ответит маркером. Результат
возвращается ей вторым ходом, наружу маркер не уходит. В потоковом режиме
маркеры вырезаются, но инструменты исполняются только в обычном ответе.

## HTTP

```bash
angela serve --port 8090
```

Если сервер доступен по сети, поставь токен:

```bash
export ANGELA_HTTP_TOKEN="длинный-секрет"
angela serve --host 0.0.0.0 --port 8090
```

Тогда `/chat`, `/remember`, `/tool` требуют:

```text
Authorization: Bearer <токен>
```

Без токена сервер слушает только `127.0.0.1`.

Полное описание — [docs/API.md](docs/API.md).

```bash
curl http://127.0.0.1:8090/health
curl -X POST http://127.0.0.1:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"привет"}'
```

Поток:

```bash
curl -N -X POST http://127.0.0.1:8090/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"привет","stream":true}'
```

## Docker

```bash
docker compose up --build
```

По умолчанию контейнер поднимается в `ANGELA_MOCK=1` и не требует модели.
Для реальной модели поменяй окружение в `docker-compose.yml`.

## Telegram

```bash
export ANGELA_TELEGRAM_TOKEN="123456:ABC..."
angela telegram --allow 123456789
```

Подробно — [docs/TELEGRAM.md](docs/TELEGRAM.md). Для проверки без модели:

```bash
angela --mock telegram
```

## Persona pack

Персона — это папка, а не правка кода:

```text
personas/default/
  persona.json        имя, описание, язык, голос
  system_prompt.txt   характер
  examples.jsonl      примеры голоса
```

```bash
angela personas
ANGELA_PERSONA=blank angela chat
```

Своя персона:

```bash
cp -r personas/blank personas/my-name
# правишь system_prompt.txt и persona.json
ANGELA_PERSONA=my-name angela chat
```

## Архитектура

```text
CLI / HTTP
    │
    ▼
 persona pack ──► system prompt + examples
    │
    ▼
 OpenAI-совместимый провайдер
    │
    ▼
 SQLite-память ◄── история между запусками
```

Слои контекста в полном рантайме: стабильное ядро → состояние → память →
история → напоминание. Подробнее — [ARCHITECTURE.md](ARCHITECTURE.md),
кейс — [PORTFOLIO.md](PORTFOLIO.md).

## Структура репозитория

```text
angela_public/   запускаемое ядро: CLI, HTTP, провайдер, SQLite, факты
personas/        persona packs
docs/            API и обложка
tests/           публичные тесты
modules/         очищенные модули (часть — готовые интерфейсы)
telegram/        публичный поток хода, не полный транспорт
angela_core/     публичная часть ядра личности
stubs/           описание того, что осталось в приватном рантайме
tools/           status server
```

Важно: `stubs/` — это **не рабочий код**, а карта недостающих частей.
Живой запуск идёт через `angela_public/`; `telegram/` и `modules/`
показывают интерфейсы, но не заменяют `angela_public`.

## Тесты

```bash
python -m pytest tests -q
```

```text
84 passed
```

Тесты не требуют личных данных: профили и состояние подменяются временными
файлами.

## Что уже работает

- CLI-диалог;
- HTTP `/health`, `/chat`, `/chat` SSE;
- Docker / compose;
- SQLite-память + миграция старого JSON;
- факты о человеке и куб настроения;
- RAG-заметки на FTS5;
- Telegram-адаптер;
- инструменты `time`, `remember`, `search`;
- mock-режим;
- конфиг `angela.toml` + env;
- persona pack с примерами;
- провайдер без внешних зависимостей.

## Ограничения

- это **v0.4**, а не готовый продукт;
- Telegram-адаптер — только текст;
- память — SQLite-история, факты, FTS5-заметки;
- семантический RAG — опционально, с e5 и доп. зависимостями;
- нет голоса/TTS/STT;
- инструменты простые: время и заметки;
- рассчитано на один процесс, без очередей.

## Roadmap

- [x] CLI + провайдер + SQLite;
- [x] persona pack;
- [x] HTTP API;
- [x] конфиг и `init`;
- [x] mock-режим и факты;
- [x] стриминг;
- [x] Docker / compose;
- [x] RAG-заметки на FTS5;
- [x] Telegram-адаптер;
- [x] простые инструменты;
- [x] опциональный семантический RAG;
- [ ] публикация пакета.

## Приватность

В репозитории намеренно нет:

- личных диалогов, имён и досье;
- NSFW-сцен;
- `.env`, токенов, SSH-ключей;
- локальных баз, профилей и логов.

## Лицензия

MIT, см. [LICENSE](LICENSE).

## Темы для GitHub

`llm` `ai-agents` `persona` `chatbot` `russian` `llama-cpp` `sqlite` `python`
