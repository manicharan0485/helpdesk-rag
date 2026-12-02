# HANDOFF

## Status
| Stage | State |
|---|---|
| 0 Plan, docs, 8 runbooks | DONE (awaiting user review) |
| 1 Ingestion + retrieval | Not started |
| 2 /ask API + guardrail + LLM clients | Not started |
| 3 Evaluation | Not started |
| 4 Tool calling | Not started |
| 5 Frontend, Docker Compose, CI | Not started |

## Machine setup (Windows 11, 31.5 GB RAM, no NVIDIA GPU)
Needed before Stage 1 can be run:
- Python 3.12 (machine currently has only 3.14)
- Docker Desktop running (for PostgreSQL + pgvector)
- Ollama with `nomic-embed-text` and a chat model (`llama3.1` or smaller `llama3.2`)

Copy `.env.example` to `.env` and fill it in. Never commit `.env`.

## Known problems
- The "not found" threshold is a guess until Stage 3.
- Runbook UI steps are unverified fiction.
