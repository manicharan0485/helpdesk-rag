// Types mirror the FastAPI response models in app/main.py.

export interface Source {
  source: string;
  heading: string;
  score: number;
}

export interface ToolCall {
  tool: string;
  arguments: Record<string, unknown>;
  allowed: boolean;
  result: Record<string, unknown>;
}

export interface AskResponse {
  answer: string;
  sources: Source[];
  answered_from_runbooks: boolean;
  tool_calls: ToolCall[];
}

/** Ask the API a question. `userEmail` is a DEMO-ONLY stand-in for a real SSO login (ADR-011). */
export async function ask(question: string, userEmail: string | null): Promise<AskResponse> {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, user_email: userEmail }),
  });
  if (!response.ok) {
    // The API deliberately returns a generic message on 503 (no internal details).
    const detail =
      response.status === 503
        ? "The assistant is temporarily unavailable."
        : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return (await response.json()) as AskResponse;
}
