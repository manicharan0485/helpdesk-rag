# HANDOFF

## Status
| Stage | State |
|---|---|
| 0 Plan, docs, 8 runbooks | DONE (awaiting user review) |
| 1 Ingestion + retrieval | DONE (15 tests pass with DB; live-checked with real embeddings) |
| 2 /ask API + guardrail + LLM clients | DONE with local llama3.2 (39 tests pass; Claude API path NOT run live) |
| 3 Evaluation | DONE (42 questions, threshold 0.60 chosen from measurements; see eval/results.md) |
| 4 Tool calling | DONE with local llama3.2 (87 tests pass; Claude tool path NOT run live) |
| 5 Frontend, Docker Compose, CI | DONE (full compose incl. its own Ollama verified 2026-12-02). CI green on GitHub (commit 8cad86f, after one fix) |

## Machine setup (Windows 11, 31.5 GB RAM, no NVIDIA GPU)
Installed and working (Stage 1):
- Python 3.12.10 (installed alongside the system 3.14; the project venv uses 3.12)
- Docker Desktop running (for PostgreSQL + pgvector)
- Ollama with `nomic-embed-text` and a chat model (`llama3.1` or smaller `llama3.2`)

Copy `.env.example` to `.env` and fill it in. Never commit `.env`.

## Known problems
- The "not found" threshold is a guess until Stage 3.
- Runbook UI steps are unverified fiction.


## Run it
```powershell
docker compose up -d                      # PostgreSQL + pgvector
py -3.12 -m venv .venv; .\.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env               # then edit if needed
.\.venv\Scripts\python -m app.ingest      # load runbooks
.\.venv\Scripts\python -m pytest -q
```
Ollama models needed: `nomic-embed-text`, `llama3.2` (`ollama pull <name>`).
Use `127.0.0.1`, not `localhost` (IPv6 stall on Windows, ADR-008).


## Run the API
```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod -Uri http://127.0.0.1:8000/ask -Method Post -ContentType 'application/json' -Body '{"question":"Why can I not connect to the VPN, error 809?"}'
```
To use Claude instead: put `ANTHROPIC_API_KEY=...` in `.env` (never in chat or git) and set `LLM_PROVIDER=anthropic`.




## Run the whole stack (Stage 5)
```powershell
docker compose up --build      # db, ollama + model download, ingest, api, frontend
# open http://localhost:8080   (FRONTEND_PORT in .env changes the port)
```
Frontend development: `cd frontend; npm install; npm run dev` (open http://localhost:5173, the
API must be running on 127.0.0.1:8000). Retrieval gate locally:
`python -m eval.run_eval --min-hit-at-k 0.95 --max-false-reject 0`.

Verified in Stage 5: both images build; with `DOCKER_OLLAMA_BASE_URL=http://host.docker.internal:11434`
(the host's Ollama) ingest loaded 52 chunks, /health reported the database up, and a docs question
and a tool question were answered through nginx; the page rendered and answered in a browser.
Later the full stack was also run on a clean volume with `docker compose up --build`: model-pull downloaded both models, ingest loaded the runbooks, and a Wi-Fi question was answered through nginx in 43 s. NOT verified: the Claude path. Observed: in that answer the model cited [vpn-troubleshooting.md] in its text although the correct source (shown in the sources list) was wifi-and-network.md, the known citation-naming weakness.

Claude check: put ANTHROPIC_API_KEY in .env, then `python -m app.check_claude` (3 live calls). Not yet run by anyone; model ID unconfirmed.
