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
