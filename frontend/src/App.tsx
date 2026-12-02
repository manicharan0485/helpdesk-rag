import { FormEvent, useState } from "react";
import { ask, AskResponse } from "./api";

// Where "view source" links point. Runbooks are fictional; this is just their location in the repo.
const RUNBOOK_BASE: string =
  import.meta.env.VITE_RUNBOOK_BASE_URL ??
  "https://github.com/manicharan0485/helpdesk-rag/blob/main/docs/runbooks/";

// DEMO ONLY: pick who you are. A real deployment takes this from the SSO session, not a dropdown.
const DEMO_USERS = [
  { label: "Not signed in (docs only)", email: "" },
  { label: "Alice (BitLocker off)", email: "alice.smith@contoso.example" },
  { label: "Bob (compliant)", email: "bob.jones@contoso.example" },
  { label: "Carol (updates overdue)", email: "carol.diaz@contoso.example" },
  { label: "Dave (no devices)", email: "dave.wilson@contoso.example" },
  { label: "Erin (tablet issue)", email: "erin.patel@contoso.example" },
];

interface Turn {
  question: string;
  reply?: AskResponse;
  error?: string;
}

export default function App() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 3 || busy) return;
    setBusy(true);
    setQuestion("");
    let turn: Turn;
    try {
      turn = { question: text, reply: await ask(text, email || null) };
    } catch (err) {
      turn = {
        question: text,
        error: err instanceof Error ? err.message : "Something went wrong.",
      };
    }
    setTurns((previous) => [...previous, turn]);
    setBusy(false);
  }

  return (
    <main>
      <h1>Contoso IT Helpdesk Assistant</h1>
      <p className="hint">
        Answers come only from the internal runbooks (fictional demo data). If they don't cover your
        question, the assistant says so.
      </p>

      <label className="who">
        Demo user (stand-in for single sign-on):{" "}
        <select value={email} onChange={(e) => setEmail(e.target.value)}>
          {DEMO_USERS.map((u) => (
            <option key={u.email} value={u.email}>
              {u.label}
            </option>
          ))}
        </select>
      </label>

      <section aria-live="polite">
        {turns.map((turn, index) => (
          <article key={index}>
            <p className="question">{turn.question}</p>
            {turn.error && <p className="error">{turn.error}</p>}
            {turn.reply && <Reply reply={turn.reply} />}
          </article>
        ))}
        {busy && <p className="hint">Thinking… a local model can take 15 to 60 seconds.</p>}
      </section>

      <form onSubmit={submit}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. How do I reset my password?"
          maxLength={1000}
          aria-label="Your question"
        />
        <button type="submit" disabled={busy || question.trim().length < 3}>
          Ask
        </button>
      </form>
    </main>
  );
}

function Reply({ reply }: { reply: AskResponse }) {
  return (
    <div className={reply.answered_from_runbooks ? "answer" : "answer unknown"}>
      <p>{reply.answer}</p>
      {reply.tool_calls.length > 0 && (
        <p className="tool">
          Device lookup:{" "}
          {reply.tool_calls
            .map((t) => (t.allowed ? "checked your devices" : "refused (not your account)"))
            .join(", ")}
        </p>
      )}
      {reply.sources.length > 0 && (
        <ul className="sources">
          {reply.sources.map((s) => (
            <li key={`${s.source}#${s.heading}`}>
              <a href={RUNBOOK_BASE + s.source} target="_blank" rel="noreferrer">
                {s.source}
              </a>{" "}
              — {s.heading} <span className="score">(match {s.score.toFixed(2)})</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
