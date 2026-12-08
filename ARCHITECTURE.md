# Architecture

```text
Telegram / bridge
        │
        ▼
  message router
        │
        ├── gates: pause / privacy / rate limit / transcribe-only
        ▼
  context builder
    ├── core: identity, voice, boundaries
    ├── state: mood, trust, intimacy, grudge, activity
    ├── relation: dossier, address terms, nicknames
    ├── memory: RAG, episodes, diary
    ├── game: state of Fallout bridge
    └── history: recent turns
        │
        ▼
  LLM (local llama.cpp)
        │
        ▼
  candidate selector → clean/finalize → delivery
        │
        ├── sticker / voice / drawing
        └── event log + status
```

## Principles

- Context is layered: stable core first, volatile state last.
- The stable prefix is cacheable; only the tail changes.
- Memory is retrieval, not a full archive.
- The agent may say «не знаю» instead of inventing.
- Tools are optional; a tool failure must not kill the dialogue.
- Personal data never leaves the local runtime.

## Public boundary

The public repo contains interfaces and cleaned modules only. Runtime data,
profiles, logs and secrets stay local.
