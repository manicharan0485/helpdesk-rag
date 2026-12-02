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
**Status:** Pending
**Decision:** Start with a guessed value of 0.55 (clearly marked as a guess), then **replace it
with a value chosen from measured scores** of covered vs uncovered questions in Stage 3.
**Why pending:** A guessed threshold is not defensible. We will record the score
distributions and the chosen cut-off here.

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
