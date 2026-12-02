# Architecture

helpdesk-rag answers employee IT questions from internal runbooks (Contoso, fictional).
It must **cite sources** and say **"I don't know"** when the runbooks do not cover a question.

## Folder structure (target)

```
helpdesk-rag/
  app/            FastAPI app, config, chunking, embeddings, retrieval, LLM clients
  tests/          pytest tests
  eval/           questions.yaml, run_eval.py, results.md      (Stage 3)
  data/           devices.json mock Intune data                 (Stage 4)
  docs/           this file, DECISIONS.md, runbooks/
  frontend/       React + TypeScript chat page                   (Stage 5)
  docker-compose.yml                                             (Stage 5)
```

## Data flow

1. **Ingest** (offline, run once or when runbooks change): read each `docs/runbooks/*.md`,
   split by `##` heading (with overlap), embed each chunk with Ollama `nomic-embed-text`,
   store text + vector + source file + heading in PostgreSQL (pgvector).
2. **Ask** (`POST /ask`): embed the question, fetch top-k nearest chunks with similarity scores.
3. **Guardrail**: if the best score is below the threshold, return the fixed
   "I don't know" answer **without calling the LLM**.
4. **Answer**: otherwise send the chunks + question to the LLM with a system prompt that
   forces answering only from the context and citing sources. Return answer + sources.

```mermaid
flowchart LR
    R[docs/runbooks/*.md] --> C[Chunk by ## heading]
    C --> E1[Embed: nomic-embed-text]
    E1 --> DB[(PostgreSQL + pgvector)]
    Q[Employee question] --> API[FastAPI POST /ask]
    API --> E2[Embed question]
    E2 --> DB
    DB -->|top-k chunks + scores| G{Best score >= threshold?}
    G -- No --> NF["I don't know" answer, no LLM call]
    G -- Yes --> L[LLM: Ollama or Claude API]
    L --> A[Answer + cited sources]
```

## Key components (planned modules in `app/`)

| Module | Job |
|---|---|
| `config.py` | Reads settings from environment / `.env` (pydantic-settings) |
| `chunking.py` | Markdown to chunks by `##` heading with overlap |
| `embeddings.py` | Calls Ollama to turn text into vectors |
| `db.py` | psycopg connection, schema, insert, similarity search |
| `ingest.py` | Command-line ingestion |
| `retrieval.py` | Top-k search returning chunks + scores |
| `llm.py` | `LLM_PROVIDER` switch: Ollama or Anthropic chat client |
| `prompts.py` | System prompt (cite sources, no outside knowledge) |
| `main.py` | FastAPI: `GET /health`, `POST /ask` |

## Stage 4: tool calling

```mermaid
flowchart LR
    Q[Question + signed-in user email] --> R[Retrieve + guardrail]
    R -->|no relevant runbook| NF["I don't know"]
    R -->|relevant| G{Compliance runbook retrieved?}
    G -- No --> L1[LLM answers from docs]
    G -- Yes --> L2[LLM may call get_device_compliance]
    L2 --> A{Email == signed-in user?}
    A -- No --> D[Refuse, log, no data]
    A -- Yes --> T[Read data/devices.json, log]
    T --> L3[LLM final answer + runbook steps]
    D --> L3
```
Every tool call (allowed or refused) is written to `logs/tool_calls.jsonl`.
