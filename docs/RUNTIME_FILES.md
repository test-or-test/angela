# Runtime files

Что создаётся при запуске и **не** попадает в git.

## Обычный запуск

```text
data/angela.db      SQLite: история, факты, mood, RAG-заметки
```

Появляется после первого `angela chat` / `angela serve`.

## Demo

```bash
angela init --demo
```

Создаёт:

```text
data/demo/angela.db   вымышленный профиль: Демо
angela.toml           data_dir = "data/demo"
```

Демо-факты помечены `source=demo`, не `user`.

## Docker

```text
/data/angela.db     внутри контейнера, наружу — ./data
```

## Чего здесь нет

```text
profiles/     — приватный рантайм
memory/rag.db — RAG в приватном рантайме
logs/         — только локально
.env          — секреты
```

Все перечисленные пути в `.gitignore`.
