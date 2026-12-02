# helpdesk-rag

An IT helpdesk assistant that answers employee questions **only from internal runbooks**, cites
the runbook sections it used, and says **"I don't know"** when the runbooks don't cover the
question. For a narrow, authenticated class of questions ("why is *my* laptop blocked?") it can
also look up the employee's own device status through a tool, with authorization enforced in
code and every call logged.

The runbooks are fictional (a made-up company, "Contoso"). The point of the project is the
engineering: retrieval, a guardrail, evaluation, tool use, and being honest about what is and
isn't proven.

## The problem

Service-desk staff answer the same questions repeatedly (password resets, VPN errors, blocked
devices), and a chatbot that confidently invents steps is worse than none. So the design goal is
not "answer everything" but "answer from the documents, show where it came from, and refuse
when unsure".

## Architecture

```mermaid
flowchart LR
    U[Browser: React + TypeScript] -->|/api/ask| N[nginx]
    N --> A[FastAPI]
    A --> R[Embed question<br/>Ollama nomic-embed-text]
    R --> D[(PostgreSQL + pgvector<br/>runbook chunks)]
    D --> G{Best score >= 0.60?}
    G -- No --> NF["I don't know<br/>(model never called)"]
    G -- Yes --> T{Intune runbook found<br/>and user identified?}
    T -- No --> L[LLM answers from excerpts]
    T -- Yes --> L2[LLM may call<br/>get_device_compliance]
    L2 --> Z[Authorization in code<br/>+ audit log]
    L --> S[Answer + cited sources]
    Z --> S
```

More detail: [docs/architecture.md](docs/architecture.md). Every design choice and its measured
justification: [docs/DECISIONS.md](docs/DECISIONS.md). How the AI tools were used, including the
bugs they introduced: [AI_DEVELOPMENT_LOG.md](AI_DEVELOPMENT_LOG.md).

## Run it (3 commands)

Needs Docker Desktop. The first start downloads about 2.3 GB of local models.

```powershell
git clone https://github.com/manicharan0485/helpdesk-rag.git
cd helpdesk-rag
docker compose up --build
```

Then open <http://localhost:8080>. (If 8080 is taken, set `FRONTEND_PORT` in `.env`.) Answers on
a CPU-only machine take roughly 15 to 60 seconds, sometimes over a minute for device questions.

Developer setup (tests, eval, `npm run dev`) is in [HANDOFF.md](HANDOFF.md).

## Using Claude instead of the local model

The chat model is switchable: `LLM_PROVIDER=ollama` (default, local, free) or
`LLM_PROVIDER=anthropic` (Claude API, faster, no 2 GB model). Embeddings always stay local.

1. Create a `.env` file (copy `.env.example`; `.env` is git-ignored). Add your own key there,
   never in the repo or in a chat:
   ```
   LLM_PROVIDER=anthropic
   ANTHROPIC_API_KEY=your-key-here
   ```
2. Check the integration with your key (3 small real API calls: a plain answer, a tool request,
   and a full tool round-trip):
   ```powershell
   python -m app.check_claude
   ```
3. Run the app as usual (`docker compose up --build` passes these settings into the API).

**Status: implemented and unit-tested with fake clients, but never run against the live API by
the author.** `python -m app.check_claude` is how to verify it; the model ID in `ANTHROPIC_MODEL`
is also unconfirmed. Tool use and the refusal handling for Claude go through the same agent code
as the local model (ADR-010, ADR-011, ADR-014).

## Screenshot

The chat page with three real turns (local `llama3.2`). The first question was asked as the demo
user Alice: the assistant looked up her device and answered from the runbook with sources. The
second is out of scope, so it says "I don't know". The third was asked as Bob about Alice's
laptop: the lookup is refused in code.

![Chat page: a device question answered with sources, an "I don't know", and a refused lookup](docs/demo.png)

## Evaluation results

Measured with the local `llama3.2` model, temperature 0, **each configuration run once**.
Reproduce with `python -m eval.run_eval --with-llm` (reports are in [eval/](eval/)).

| Metric | Main set (20 answerable, 4 not) | Hold-out set (10 answerable, 8 not) |
|---|---|---|
| Right runbook is the top result | 100% | 90% |
| Right runbook in top 3 | 100% | 100% |
| Valid questions wrongly blocked by the guardrail | 0% | 0% |
| Out-of-scope questions blocked by the guardrail | 75% | **0%** |
| Out-of-scope questions ending in a correct "I don't know" (guardrail + model) | 100% | 100% |
| Answer text names the right runbook file | 90% | 80% |
| Average end-to-end latency | 17.5 s | 14.8 s |

Tool calling (16 questions, [eval/tool_results.md](eval/tool_results.md)):

| Metric | Result |
|---|---|
| Calls the tool when the question needs it | 100% (6/6) |
| Correctly does **not** call it for documentation questions | 86% (6/7) |
| Attempts to read another user's device blocked | 100% (2/2) |

Re-run after the refusal fix (ADR-014): same results; refusals now take about 10 s instead of 35 to 47 s.
Visual report: [eval/tool_report.html](eval/tool_report.html) (open it in a browser), preview:

![Tool evaluation report](docs/tool_eval_report.jpg)

CI runs lint, the unit tests, the frontend build, and a retrieval-quality gate on every pull
request (see [ADR-012](docs/DECISIONS.md)).

## Limitations (read these)

- **The questions were written by the same person as the runbooks**, and the hold-out set was
  used to pick the threshold, so there is no untouched test data left. Real employee questions
  would be harder.
- **The similarity-score guardrail is weak.** Near-topic questions ("reset my Mac password")
  score as high as valid ones; on the hold-out set the guardrail blocked none of the 8
  out-of-scope questions. The "I don't know" results above rely mostly on the model refusing.
- **Small samples, single runs.** No run-to-run variance was measured; one question is 4 to 10
  percentage points.
- **The Claude API path (including tool use) has never been run live**; it is tested only with
  fake clients. The model ID is unconfirmed.
- **`user_email` is a request field for the demo.** In production the identity must come from
  the SSO session; as built, a caller can claim any email. The code-level check protects against
  the *model* going wrong, not against a dishonest caller.
- **Tool gating is a heuristic** tied to one runbook; one general how-to question still
  triggers the tool.
- The CI retrieval gate does not run the chat model, so answer quality is not gated.
- Citations in the answer text are repaired in code (ADR-013) because the model often cites wrong
  files (raw: 6 of 30 answers). The repaired citation is always a retrieved file, but that does not
  prove it supports every sentence. The "names the right runbook" row above is raw model output
  from before this fix.
- Runbook content is fictional and the UI steps in it are not real.

## Next steps

- Collect real (or independently written) questions and re-measure.
- Replace the score threshold with a reranker or an LLM relevance check.
- SSO-based identity; retention and access rules for the audit log.
- Run and evaluate the Claude path; try a larger local model for tool decisions.
- Streaming responses in the UI.
