# AI Development Log

An honest record of how AI coding tools were used on this project: what I asked, what was
generated, what I reviewed/changed/rejected, bugs found, and what I learned.

## Stage 0: Plan, docs, sample runbooks (rebuilt from scratch, 2026-12-02)

**Context:** The earlier copy of this project (Stages 0-2) was not available on my new machine,
so I asked Claude Code to rebuild it from scratch, stage by stage, waiting for my OK after each.

**What I asked the AI to do:** Create the project skeleton, architecture doc with Mermaid
diagram, ADRs, `.gitignore`/`.env.example`, and 8 fictional IT runbooks.

**What it generated:** Folder structure, `docs/architecture.md`, `docs/DECISIONS.md`
(ADR-001 to ADR-007), 8 runbooks in `docs/runbooks/`, `.env.example`, `.gitignore`.

**What I reviewed / changed / rejected:** _To be filled in by me after reading the files._
Things I should check: that the ADR reasoning is something I can defend, and that runbook
content is plausible.

**Known limitations (honest):**
- Runbooks are fictional. Their UI steps have NOT been checked against Microsoft's current
  documentation; Outlook menu names in particular may be wrong. Each runbook says so at the top.
- The similarity threshold is only a placeholder (ADR-003, pending Stage 3 measurement).
- Nothing in the application is built or tested yet.

**Bugs found:** none yet (no code).

**What I learned:** _To be filled in._

## Stage 1: Ingestion, chunking, embeddings, pgvector, top-3 retrieval (2026-12-02)

**What I asked the AI to do:** Install the tools (Python 3.12, Ollama, pgvector via Docker),
then build chunking by `##` heading with overlap, Ollama embeddings, pgvector storage,
top-3 retrieval with scores, and tests.

**What it generated:** `app/config.py`, `chunking.py`, `embeddings.py`, `db.py`,
`retrieval.py`, `ingest.py`, `docker-compose.yml`, and 15 tests in `tests/`.

**What was verified (evidence, not claims):**
- `pytest`: 15 passed with the test database; 11 passed + 4 skipped without it.
- `ruff check`: all checks passed.
- Real ingestion with `nomic-embed-text`: 52 chunks from 8 runbooks.
- Real retrieval scores (cosine similarity), first result per question:
  VPN error 809 = 0.869 (correct runbook); forgot password = 0.831 (correct);
  "can't access email on laptop" = 0.717 (Intune runbook first, Outlook second);
  printer = 0.761 (correct). Uncovered: hotel expenses = 0.587; time off = 0.631;
  capital of France = 0.491.

**Bugs found and how we fixed them:**
1. *Tests hung forever.* On Windows, `localhost` resolves to IPv6 `::1` first; Docker's port
   proxy accepted that connection and then stalled, so psycopg waited with no timeout.
   Measured: `localhost` took 10 s (with a timeout), `127.0.0.1` took 0.0 s. Fix: use
   `127.0.0.1` in all URLs. The first hang took two 5-minute timeouts to notice; lesson: always
   run suspect network code with a timeout.
2. *My own mistake in verification:* a "run without the database" check was invalid because
   PowerShell cannot set an empty environment variable, so `.env` was still read. I only
   noticed because the pass count was identical. Redone by hiding `.env`: 11 passed, 4 skipped.

**Reviewed / changed / rejected:** _To be filled in by me._

**Known problems (not fixed, on purpose):**
- The hotel-expenses question scores 0.587, above the 0.55 placeholder threshold, so the
  guardrail would NOT reject it. This reproduces the known problem from the earlier version.
  Covered questions scored 0.71 to 0.87 and uncovered ones 0.49 to 0.63 on this tiny sample;
  the threshold will be set in Stage 3 from a proper 24-question measurement.
- The fake-embedding tests prove the plumbing and ordering, not retrieval quality.

**What I learned:** _To be filled in by me._
