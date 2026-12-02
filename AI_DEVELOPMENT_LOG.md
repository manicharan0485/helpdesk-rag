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

## Stage 2: /ask, /health, guardrail, prompt with citations, chat clients (2026-12-02)

**What I asked the AI to do:** Build `POST /ask` and `GET /health`, the "I don't know"
guardrail, a system prompt that forces citations, Ollama and Anthropic chat clients behind
`LLM_PROVIDER`, with tests, then check it with a real model.

**What it generated:** `app/prompts.py`, `llm.py`, `rag.py`, `main.py` and 24 new tests
(`test_rag.py`, `test_llm.py`, `test_api.py`). Design choice: the logic lives in `rag.py` as a
plain function that takes the retriever and chat client as arguments, so it is tested without a
database, Ollama or network.

**What was verified (evidence):**
- `pytest`: 39 passed. `ruff check`: clean.
- Live, real `llama3.2` (local, CPU) through the running API:
  - VPN error 809 -> real steps from the runbook, sources `vpn-troubleshooting.md` (0.869). ~29 s.
  - Can't access email -> Intune runbook steps cited `[intune-device-compliance.md]`. ~26 s.
  - Password reset, printer -> correct steps, correct runbook. 13-22 s.
  - "Capital of France" (score 0.49 < threshold) -> not-found answer in 1 s, **model not called**.
  - Hotel expenses (0.587, above the 0.55 placeholder) -> guardrail did NOT fire, but the model
    itself answered "I don't know", and the API reported no sources.
- Missing `ANTHROPIC_API_KEY` with `LLM_PROVIDER=anthropic` fails with a clear message.

**Bugs found and how we fixed them:**
1. *The model refused questions it could answer.* With my first system prompt, llama3.2 replied
   "I don't know" to the VPN 809 and email questions even though retrieval had found the right
   runbook. Cause: a strict "reply exactly ... if the excerpts do not contain the answer" rule
   placed first made the small model over-refuse. Evidence: a side-by-side test of two prompt
   wordings on 3 questions (old: 3/3 refused, 3 s each; new: refused only the genuinely
   uncovered hotel question). Fix: reword to "Only if NONE of the excerpts is relevant..." This
   is 3 questions x 1 run; Stage 3 must measure it properly.
2. *Model cited in a messy format.* It copied `[file | section: ...]` from my excerpt header.
   Fix: changed the excerpt header to `Excerpt from <file> (section: ...)`.
3. *A refusal came with sources attached.* When the model said "I don't know" after the
   guardrail let the chunks through, the API still returned `answered_from_runbooks=true` and
   three irrelevant sources. Fix: an answer starting "I don't know" is reported exactly like
   the guardrail case (no sources, flag false). Test added.

**NOT verified (be honest in interviews):**
- **The Claude API path has never been run live** (no API key was used). It is tested only with a
  fake client, so the request shape is checked but the real API response is not. The model ID
  `claude-sonnet-5-5` has therefore NOT been confirmed as accepted.
- Citation compliance is unmeasured: in the live runs some answers cited the file in brackets
  and some did not visibly (e.g. the password answer's first lines had no bracket). Stage 3
  should measure the citation rate.
- Local answers take 13-30 s on CPU, and some start with filler ("Based on the runbook excerpts").
- Server-side refusal fallbacks (an Anthropic beta feature) are not enabled; a refusal is turned
  into a clean 503 instead.

**Reviewed / changed / rejected:** _To be filled in by me._

**What I learned:** _To be filled in by me._
