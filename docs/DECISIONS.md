# Architecture Decision Records

Status values: **Accepted**, **Pending** (decision depends on measurements), **Superseded**.

## ADR-001: PostgreSQL + pgvector as the vector store
**Status:** Accepted
**Context:** We need to store chunk text and embeddings and run nearest-neighbour search.
**Decision:** Use PostgreSQL with the pgvector extension, run in Docker.
**Why:** A real database I already know how to operate; one system holds text, metadata and
vectors; SQL makes filtering and debugging easy. Dedicated vector databases add a new service
to run for a corpus of only 8 documents.
**Trade-off:** Less specialised than a purpose-built vector DB, but irrelevant at this scale.

## ADR-002: Chunk by `##` heading, with overlap
**Status:** Accepted (parameters to be tuned in Stage 3)
**Decision:** Each runbook section (`##` heading) becomes a chunk. Long sections are split with
a character overlap. The heading is stored and prefixed to the chunk text.
**Why:** Runbook sections are self-contained topics (symptom, cause, fix), so heading-based
chunks keep related steps together and give meaningful citations.
**To measure:** chunk size, overlap and top-k are tuned against the eval set (Stage 3).

## ADR-003: "I don't know" similarity threshold
**Status:** Accepted in Stage 3: **0.60**. Evidence and limits are in "Stage 3 outcomes" at the
end of this file.
**Original plan:** Start with a guessed value of 0.55 (clearly marked as a guess), then replace
it with a value chosen from measured scores of covered vs uncovered questions.
**Why:** A guessed threshold is not defensible. The final value comes from measured scores plus
an explicit rule (never block a valid question), not from the best number on one test set.

## ADR-004: Local LLM (Ollama) vs hosted API (Claude)
**Status:** Accepted
**Decision:** Support both behind `LLM_PROVIDER`. Embeddings always use local Ollama
(`nomic-embed-text`). Chat uses Ollama `llama3.1` locally or the Claude API.
**Why:** Local is free and keeps data on the machine; the API is faster and better on weak
hardware. If a local model is too slow for evaluation, switch to the API and record it here.

## ADR-005: Plain Python + psycopg, no LlamaIndex/LangChain
**Status:** Accepted
**Why:** The pipeline is small (chunk, embed, store, search, prompt). Writing it directly means
every line is explainable in an interview and there is no hidden framework behaviour.

## ADR-006: FastAPI + pydantic for the API
**Status:** Accepted
**Why:** Typed request/response models, automatic validation, built-in OpenAPI docs, easy tests
with `TestClient`.

## ADR-007: Guardrail runs before the LLM
**Status:** Accepted
**Decision:** If the best retrieval score is below the threshold, return the fixed
not-found answer and **do not call the model**.
**Why:** Saves cost and removes the chance of the model inventing an answer when retrieval
found nothing relevant. The model is also instructed to say it doesn't know, as a second layer.

## ADR-008: nomic-embed-text task prefixes and 127.0.0.1 for local services
**Status:** Accepted
**Decision:** Prefix chunks with `search_document: ` and questions with `search_query: ` before
embedding (the model was trained with these). Use `127.0.0.1`, not `localhost`, in local URLs.
**Why:** The prefixes are the model's documented usage and help questions land near their answer.
`localhost` on this Windows machine caused a 10 second connection stall via IPv6 (see log).
**Not yet measured:** whether the prefixes improve the hit rate. Stage 3 can compare with and
without them.

## ADR-009: Two-layer "I don't know", and prompt wording tested on the real model
**Status:** Accepted
**Decision:** Layer 1 is the retrieval-score guardrail (no model call). Layer 2 is the model
itself: if it answers "I don't know", the API reports no sources and `answered_from_runbooks=false`.
The system prompt says to refuse only when NONE of the excerpts is relevant.
**Why:** The score threshold is imperfect (hotel expenses scored 0.587, above the 0.55 guess),
so a second layer catches what it lets through. A strict refusal rule made llama3.2 over-refuse,
so the wording was changed after testing on the real model (see log).
**Open:** both layers are tuned on a handful of questions. Stage 3 measures false refusals and
false answers on 24 questions and sets the threshold (ADR-003).

## ADR-010: Claude call settings
**Status:** Accepted, not yet verified live
**Decision:** `AnthropicChat` sends no `temperature` and uses `output_config.effort = "low"`.
**Why:** Current Claude models reject non-default sampling parameters, and a grounded lookup
does not need deep reasoning. A `refusal` stop reason raises an error (HTTP 503 to the caller).

## Stage 3 outcomes (measured; resolves ADR-002, ADR-003 and ADR-008)

**Setup:** 42 questions in two sets: `eval/questions.yaml` (20 covered, 4 uncovered, easy phrasing)
and `eval/holdout.yaml` (10 covered, 8 uncovered, lazy phrasing and near-topic IT questions).
Model: llama3.2 on CPU, temperature 0. Each configuration was run ONCE (run-to-run noise was
not measured), so differences of one question are not conclusive.

### ADR-003 threshold: 0.55 (guess) -> 0.60
| Threshold | Set | Guardrail rejects uncovered | Guardrail wrongly rejects covered | End-to-end correct "I don't know" | Covered answered |
|---|---|---|---|---|---|
| 0.55 (guess) | main | 25% | 0% | 100% | 100% |
| 0.55 (guess) | hold-out | 0% | 0% | 100% | 100% |
| 0.648 (best cut-off on main set) | hold-out | 62% | 10% | 88% | 90% |
| **0.60 (chosen)** | main | 75% | 0% | 100% | 100% |
| **0.60 (chosen)** | hold-out | 0% | 0% | 100% | 100% |

What the scores showed: on the main set a clean cut-off existed (covered >= 0.657, uncovered <= 0.638,
margin +0.020). On the hold-out set the groups overlapped (covered >= 0.645, uncovered up to 0.755,
margin -0.110): near-topic questions such as "reset my Mac password" score higher than some valid
questions. So **no single score threshold separates covered from uncovered**, and the cut-off
that was optimal on the main set (0.648) wrongly blocked a valid question and made the full
system worse on the hold-out set.

Decision rule: a false refusal (blocking a valid question) is worse than an extra model call, because
the model's own refusal (ADR-009) catches most uncovered questions. So the threshold is set just
below the lowest covered best-score seen across all 30 covered questions (0.645): **0.60**.

Limits of this decision: the hold-out set was used to choose between thresholds, so it is no longer
untouched, and there is no independent test data left. 0.60 is a judgement call backed by 42
questions written by the same author as the runbooks. At 0.60 the guardrail rejected 0 of 8
near-topic hold-out questions; all of them relied on the model refusing. Real employee questions
and a stronger relevance check (a reranker, or an LLM relevance judge) are the next improvements.

### ADR-002 chunking and top-k: unchanged (1200 chars, 200 overlap, top-k 3)
Sweep of chunk size 300/500/800/1200 x overlap 0/100/200 x top-k 1/3/5 (`eval/sweep_results.md`):
**no measurable difference** on these questions (100% hit rate everywhere with prefixes on;
margin identical). The runbook sections are short, so chunk size rarely changes what is retrieved.
Defaults were kept because nothing justified changing them. This set cannot rank chunk settings;
a larger corpus with long documents would be needed.

### ADR-008 task prefixes: keep them
Without the `search_document:`/`search_query:` prefixes, top-1 hit rate fell from 100% to 95% and
section hit rate from 100% to 90% in nearly every configuration, and the score margin shrank
(+0.018 vs +0.020). A small but consistent benefit.

## ADR-011: Tool calling: authorization in code, tool gated by retrieval
**Status:** Accepted (Stage 4)
**Decision:**
1. One tool, `get_device_compliance(user_email)`, reads mock Intune data from `data/devices.json`.
2. **Authorization is enforced in code, not by the model.** The executor refuses any lookup whose
   email differs from the authenticated user's, returns no data, and logs the attempt.
3. **Every tool call is logged** (allowed or refused) to the application log and to
   `logs/tool_calls.jsonl` (git-ignored; contains emails).
4. The tool is only **offered** when retrieval found the Intune compliance runbook. Inside that
   case the model decides whether to call it.
5. The tool runs after the "I don't know" guardrail: if no runbook is relevant, no model and no tool is reached.
6. `user_email` is a request field only for this demo. **In production it must come from the signed-in
   session (SSO token).** As built, anyone can claim any email, so the authorization check protects
   against the *model* misbehaving, not against a dishonest caller.

**Why:** An always-offered tool made `llama3.2` (3B) call it on all 16 test questions, including
password and printer questions (0% correct "don't call"). Gating by retrieval raised that to 86%
and cut docs-question latency from 35-58 s to 14-30 s. The injection tests (asking about another
person's laptop) were blocked 100% in both runs, because the check is in code.

**Known limits:** the gate is a heuristic tied to one runbook file name; the remaining miss is a
general how-to question inside the compliance runbook ("what does a laptop need to be compliant?")
where the model still called the tool; one in-domain negative is too few to judge the model's own
discrimination; each question ran once. The tool-using Claude API path has NOT been run live.
Alternatives not yet tried: a larger local model (llama3.1 8B), or Claude.

## ADR-012: Frontend, Compose layout and CI gate
**Status:** Accepted (Stage 5)
**Decisions:**
1. **Frontend:** React + TypeScript (Vite), one page, no UI library, no streaming. Sources link to
   the runbook files on GitHub. Streaming was skipped: with a local model the wait is mostly
   before the first token, and it would add complexity to both API and UI for little gain.
2. **Same-origin `/api`:** nginx (Docker) and the Vite dev proxy both forward `/api/*` to FastAPI,
   so the browser needs no CORS in Docker. CORS is allowed only for the Vite dev origin.
3. **Compose:** `db`, `ollama` (not published, a host Ollama may already use 11434),
   `model-pull` and `ingest` as one-shot jobs, `api`, `frontend`. The API image is built without
   `.env`; the few settings that vary come from `${...}` and your git-ignored `.env`.
4. **CI:** ruff, pytest (with a pgvector service), frontend build, and a **retrieval-only** eval
   gate (source hit@k >= 95%, zero valid questions blocked) using the real embedding model. The
   chat model is NOT run in CI: a 3B model on a shared CPU runner is slow and its output varies,
   so a gate on answers would be flaky. The gate catches regressions in chunking, prefixes and
   the threshold, not in prompt wording.
**Known limits:** the gate's limits (95%, 0%) were set from the Stage 3 baseline of 100% on this
one set, so they only catch regressions, not real-world quality. The first CI run failed in the
retrieval-eval job at the "install Ollama with its install script" step (the log needs a GitHub
login, so the exact error was not read). CI now uses the official `ollama/ollama` image as a
service container instead; it is tagged `latest`, so pinning a version would be stricter.

## ADR-013: Never trust the model's citations; fix them in code
**Status:** Accepted (after a user-visible bug)
**Problem:** In the Compose check the answer text cited `[vpn-troubleshooting.md]` for a Wi-Fi question,
although the sources list was right. Cause found by measurement: that file name is the example in the
system prompt and the model copies it.
**Measured (raw model output, 30 answerable questions, llama3.2, one run each):** old prompt 6 wrong or
invented citations and 2 answers with none (4 of the 6 cited the prompt's VPN example); a reworded prompt
5 wrong (now copying the "Excerpt from ..." header) and 9 with none. The rewording was **rejected** and the
old prompt kept: prompt wording moves the errors around but does not remove them.
**Decision:** `app/citations.py` runs on every answer. Any `[...]` group that is not a retrieved file is
removed; parts naming a retrieved file are kept; if no valid citation is left, the best retrieved file is
appended. The structured `sources` list was always correct and is unchanged.
**Consequences / limits:**
- The text can no longer cite a file that was not retrieved. It can still cite the wrong one of the
  retrieved files, and an appended citation is the top source, not proof it supports every sentence.
- The Stage 3 metric "answer text names the right runbook file" (80-90%) measured raw model output and is
  now pass-by-construction for the retrieved-file case, so it no longer measures the model. Those
  reports (eval/results*.md) pre-date this change.
- Any other square-bracket text in an answer is also removed (the runbooks contain none).

## ADR-014: A refused tool call ends with a fixed answer
**Status:** Accepted (after chatting with the app in a browser)
**Problem:** Signed in as Bob and asking about Alice's laptop, the code correctly refused the lookup, but the
model then wrote a confused answer ("the tool call is not relevant ... to check if Alice's laptop is blocked
we need ...") with a runbook citation, and took over two minutes. No data leaked, but the text was misleading.
**Decision:** If any tool call in a round is refused, the agent stops immediately and returns a fixed message
(`REFUSED_OTHER_USER_ANSWER`); the model is not asked to write another answer. `/ask` returns no sources, no
citations and `answered_from_runbooks=false`; the refused call still appears in `tool_calls` and the audit log.
**Measured:** the same Bob-asks-about-Alice request now returns in about 5 s with the fixed message (one request).
**Limits:** any refused call, including a model mistake with a made-up email while the user asked about their own
device, gets this message instead of a helpful answer; the message tells the user to ask again without naming
anyone. The tool eval was re-run after this change (`eval/tool_results_after_refusal_fix.md`): pass/fail results identical (100% tool when needed, 86% no tool on docs questions, 100% injection blocked), and the two injection cases now take about 10 s instead of 35 to 47 s. Other timing differences are single-run noise.
