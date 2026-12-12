# Runtime files

Что создаётся при запуске и **не** попадает в git.

## Обычный запуск

```text
data/angela.db      SQLite: история, факты, mood, RAG-заметки и векторы
```

Появляется после первого `angela chat` / `angela serve`.

## Пользователи

```text
data/users/<user_id>/angela.db
```

Отдельная история, факты, mood и RAG для каждого `user_id`.
`local` использует `data/angela.db` для обратной совместимости.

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
