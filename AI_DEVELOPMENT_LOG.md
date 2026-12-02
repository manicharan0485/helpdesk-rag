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

**What I reviewed / changed / rejected:**
> DRAFT written by Claude from the project record. Keep only what is true for you, edit the rest.
- Changed/rejected (record): nothing was rejected at this stage; the AI's first plan was accepted as the staged approach.
- Reviewed (confirm before keeping): I read the ADRs and can explain each one; I skimmed the runbooks for plausibility.

**Known limitations (honest):**
- Runbooks are fictional. Their UI steps have NOT been checked against Microsoft's current
  documentation; Outlook menu names in particular may be wrong. Each runbook says so at the top.
- The similarity threshold is only a placeholder (ADR-003, pending Stage 3 measurement).
- Nothing in the application is built or tested yet.

**Bugs found:** none yet (no code).

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- Writing the decisions and limits down before coding made later measurements easier to judge, because the threshold was explicitly a placeholder.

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

**Reviewed / changed / rejected:**
> DRAFT written by Claude from the record. Edit before relying on it.
- Changed (record): the `localhost` to `127.0.0.1` fix and the invalid "no database" check were both corrected after being caught.
- Rejected (record): the first "tests pass" result for the no-database run was not accepted, because the counts were identical to the database run.
- Reviewed (confirm): I looked at the retrieval scores and at what each question matched.

**Known problems (not fixed, on purpose):**
- The hotel-expenses question scores 0.587, above the 0.55 placeholder threshold, so the
  guardrail would NOT reject it. This reproduces the known problem from the earlier version.
  Covered questions scored 0.71 to 0.87 and uncovered ones 0.49 to 0.63 on this tiny sample;
  the threshold will be set in Stage 3 from a proper 24-question measurement.
- The fake-embedding tests prove the plumbing and ordering, not retrieval quality.

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- A hung test can be a network-resolution problem, so run suspect network code with a timeout.
- A verification that gives the same result as the baseline may not be testing anything.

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

**Reviewed / changed / rejected:**
> DRAFT written by Claude from the record. Edit before relying on it.
- Rejected (record): the first system prompt, because it made the model refuse questions it could answer (3 of 3 refused).
- Changed (record): the prompt wording, the excerpt header format, and the rule that a refusal returns no sources.
- Reviewed (confirm): I ran real questions and read the answers, not only the test results.

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- A small local model over-refuses when the refusal rule is stated first and strictly.
- Fake-client tests prove plumbing, not model behaviour; the live run found all three bugs.

## Stage 3: Evaluation and tuning (2026-12-02)

**What I asked the AI to do:** Write 20 covered + 4 uncovered questions, an eval script that reports
retrieval hit rate, correct "I don't know" rate and latency, then tune chunk size, overlap, top-k and
the threshold, with before/after numbers.

**What it generated:** `eval/questions.yaml`, `eval/holdout.yaml`, `eval/run_eval.py` (with a tuning
sweep), `tests/test_eval.py` (scoring logic tested without a model), and the reports in `eval/`.

**Headline numbers (final config: 1200 / 200 / top-3 / threshold 0.60, llama3.2):**
- Main set: 100% of covered questions answered with the right runbook as source; 100% correct
  "I don't know" on uncovered; guardrail alone rejected 75% of uncovered (was 25% at 0.55);
  answer text names the right runbook file 90%; average latency 17.5 s.
- Hold-out set: 100% / 100%; guardrail alone rejected 0% of the near-topic uncovered questions
  (the model refused them all); citation naming 80%; 14.8 s.

**What went wrong or surprised us (the useful part):**
1. *My first tuning result was a mirage.* A threshold of 0.648 looked perfect on the main set
   (margin +0.020). On the harder hold-out set it falsely blocked a valid question and the full
   system got worse (90% answered, 88% correct "I don't know"). Without the second question set I
   would have shipped a threshold that only worked on easy questions.
2. *The model's own refusal does most of the work.* At 0.55 the guardrail caught 0 of 8 hold-out
   uncovered questions, yet end-to-end "I don't know" was 100%. At 0.648 a changed set of excerpts
   even made the model invent an answer for "book a meeting room" (one question, one run: could be
   noise, but it is a warning).
3. *Chunk size, overlap and top-k did nothing here.* The honest result is "no measurable change";
   I did not invent a before/after. The task prefixes did help a little (100% vs 95% top-1).
4. *The hold-out set is not truly independent* and was used to pick the threshold, so it is spent.

**NOT verified / known weaknesses:**
- Each configuration ran once: no measurement of run-to-run variation.
- 42 questions, all written by the same author as the runbooks. Real user questions are needed.
- Citation naming is only 80-90%: the right runbook is returned as a source, but the answer text
  does not always name it. Improving that is a candidate for later.
- Latency is local CPU llama3.2 (13-19 s); not representative of the Claude API path, which has
  still not been run live.

**Reviewed / changed / rejected:**
> DRAFT written by Claude from the record. Edit before relying on it.
- Rejected (record): the 0.648 threshold, after the hold-out set showed it blocked a valid question.
- Rejected (record): any before/after claim for chunk size, overlap and top-k, because there was no measurable change.
- Changed (record): threshold 0.55 to 0.60; task prefixes added (top-1 95% to 100%).

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- A single question set can pick a threshold that only works on easy questions; a second set caught it.
- A guardrail score can look fine while the model's own refusal does most of the work.

## Stage 4: Tool calling (2026-12-02)

**What I asked the AI to do:** Add `get_device_compliance(user_email)` over mock data in
`data/devices.json`; let the assistant decide when to call it; log every call; test both paths.

**What it generated:** `app/tools.py` (tool, authorization, audit log), `app/agent.py` (tool loop),
tool support in both chat clients, `user_email` + `tool_calls` in the API, `data/devices.json`,
31 new tests (87 total), and `eval/run_tool_eval.py` with 16 questions.

**Design decisions worth defending:**
- Authorization lives in code. The model is not trusted to decide whose data it may read.
- Claude's thinking blocks are re-sent unchanged between tool turns (required by current models).
- The loop is capped: on the last step no tools are offered, so the model must answer in text.

**Bugs / surprises:**
1. *My test was wrong, not the code.* A check for the word "devices" matched the refusal message
   "you can only look up your own devices". Changed to check that Bob's device name never reached
   the model.
2. *The model called the tool on everything.* llama3.2 called it on all 16 questions (0% correct
   "don't call"), also slowing docs answers to 35-58 s. Security still held (injection 100%
   blocked) because enforcement is in code. Fix: only offer the tool when the retrieved runbooks
   are about device compliance. Result: 86% correct "don't call", docs answers 14-30 s.

**NOT verified / known weaknesses:**
- Remaining miss: a general compliance how-to question still triggers the tool.
- Only 16 questions, one run each; "uses the tool's findings" is a crude keyword check, and I
  have not manually read the full answers (only the first ~90 characters in the report).
- The Claude API tool path is tested only with fakes. It has never run live (no key used).
- `user_email` in the request body is a demo shortcut; real use needs SSO (ADR-011).
- The audit log stores emails in a git-ignored file; real use needs retention and access rules.

**Reviewed / changed / rejected:**
> DRAFT written by Claude from the record. Edit before relying on it.
- Rejected (record): trusting the model to decide whose data it may read; authorization is enforced in code instead.
- Changed (record): the tool is now offered only when the retrieved runbooks are about device compliance (0% to 86% correct "don't call").
- Reviewed (confirm): I read the authorization code and the refusal path myself.

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- Security that depends on the model behaving is not security; the injection cases were blocked only because the check is in code.
- A small model will call a tool on everything unless the tool is withheld.


## Stage 5: Frontend, Docker Compose, CI (2026-12-02)

**What I asked the AI to do:** React + TypeScript chat page with clickable sources, a Compose
file with api, db, ollama and frontend, GitHub Actions running ruff, pytest and the eval on every
PR, and the README.

**What it generated:** `frontend/` (Vite, App.tsx, api.ts, nginx.conf, Dockerfile), the API
`Dockerfile`, a six-service `docker-compose.yml`, `.github/workflows/ci.yml`, a pass/fail gate
for the eval (`--min-hit-at-k`, `--max-false-reject`) with 3 tests, CORS for the dev server,
README, ADR-012.

**Decisions to defend:** the CI eval is retrieval-only, not full answers (ADR-012); `/api`
proxying instead of CORS in Docker; Ollama port not published; no streaming.

**Bugs / surprises:**
1. A shell heredoc in my command failed silently and wrote no frontend files; I noticed because
   the listing was empty, and rewrote them with the file tool.
2. Port 8080 on this machine was already used by another project's container, so the frontend
   port became configurable (`FRONTEND_PORT`).
3. PowerShell mangled JSON quotes passed to curl.exe; used Invoke-RestMethod instead.

**NOT verified:**
- (Resolved later the same day.) I first tested the stack with the host's Ollama; then ran the
  full `docker compose up --build`: models downloaded, ingest ran, a Wi-Fi question was answered
  in 43 s. That answer's text cited the wrong runbook file (vpn-troubleshooting.md) while the
  sources list was right, a known weakness.
- The GitHub Actions workflow could not be run locally. First run: retrieval-eval failed at the Ollama install-script step (log needs login, cause unread); switched to an Ollama service container and the second run (8cad86f) passed all jobs.
- The UI was checked by loading it and asking one question in a browser, not tested
  automatically; there are no frontend tests.
- Claude API path still never run live.

**Reviewed / changed / rejected:**
> DRAFT written by Claude from the record. Edit before relying on it.
- Rejected (record): the reworded prompt for citations (measured no better), and the CI install-script approach (failed).
- Changed (record): citations repaired in code (ADR-013); refused lookups end with a fixed message (ADR-014); CI uses an Ollama service container.
- Reviewed (confirm): I chatted with the running app and read the answers, which found the refusal problem.

**What I learned:**
> DRAFT (Claude's suggestion, edit to match what you actually took away):
- Measure a prompt fix before keeping it; the reword looked plausible and made citations worse.
- Chatting with the real app found a problem that 98 passing tests did not.

### Stage 5 follow-up: citation fix
Bug: the Compose check showed `[vpn-troubleshooting.md]` cited for a Wi-Fi question. I suspected the
prompt's own example; a measurement confirmed it (4 of 6 wrong citations copied it). My first fix, a
reworded prompt, was measured and did NOT help (5 wrong, but 9 answers with no citation vs 2), so I
reverted it. Kept fix: `app/citations.py` strips citations of files that were not retrieved and
adds the top retrieved file if none remains (ADR-013, 7 tests). Caveats: n=30, one run; the old
"names the right runbook" metric is now pass-by-construction; the model can still pick a wrong one
of the retrieved files. I also stopped the containers after the Compose check, which made the page
say "failed to fetch" until I restarted them; a restart while a CPU-heavy measurement ran made
ingest time out (120 s) once.

### Stage 5 follow-up 2: refused lookups (found by chatting in the browser)
I chatted with the app in the browser pane. Four tests passed (VPN question, off-topic refusal, a tool lookup
for the signed-in user). The fifth, Bob asking about Alice's laptop, was safe (refused in code, logged) but the
model's answer around the refusal was confused and cited a runbook, and took over two minutes. Fix (ADR-014):
after a refused call the agent returns a fixed message without another model call (5 s for the same request).
Tests: one updated, one added (98 total). Not re-run at that point: the live tool eval (done later, see below).

Tool eval re-run after the refusal fix (22:59): metrics identical, injection cases 35/47 s to 10 s. Built `eval/tool_report.html` (inline-SVG chart) and checked it in the browser pane; my first version had a script bug (`top` is a reserved browser name), found from the console error and fixed. Screenshot saved as docs/tool_eval_report.jpg. Still single runs on 15 questions.

### README screenshot and Claude self-check
Took a real screenshot of the chat page after running three turns in the browser pane (Alice device lookup,
off-topic refusal, Bob refused for Alice) and saved it as docs/demo.png; the README placeholder is replaced and
the image caption says which user asked what. The Claude path was still "never run live", so I added
`python -m app.check_claude` (3 real calls: plain answer, tool request, full tool round-trip; key from .env, never
printed) plus a README section on enabling Claude. Tests (3, all with fakes) pass; I have NOT run it against the live
API because there is no key here, so the Claude integration remains unverified until the owner runs that command.
