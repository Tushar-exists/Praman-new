/** Everything the site asks the server for. The types follow praman/routes. */

export type Switches = {
  words: boolean;
  meaning: boolean;
  graph: boolean;
  graph_steps: 1 | 2;
  outline: boolean;
  rerank: boolean;
  compare: number;
  second_look: boolean;
  limit: 5 | 10 | 20 | null;
};
/** How a version joins the searches: see praman/settings.py. Older versions keep the old way. */
export const FORMAT = 2;
export type Settings = Switches & { format: number; weak_below: number; answer_above: number };
export type KeyInfo = {
  id: string;
  name: string;
  active_version: number;
  read_only: number;
  created: number;
};
export type Version = { number: number; active: boolean; created: number; settings: Settings };
export type Doc = {
  id: number;
  name: string;
  created: number;
  trusted: number;
  passages: number;
  orders: number;
  sections: number;
};
export type Change = { id: number; at: number; action: string; name: string };
export type Proof = { source: number; before: string; after: string };
export type Source = { document: string; text: string; ranks: Record<string, number> };
export type Reply = {
  status: "answered" | "refused";
  answer: string | null;
  reason: "no_proof" | "nothing_found" | "search_skipped" | null;
  proof: Proof | null;
  sources: Source[];
  version: number;
  confidence: number | null;
  timings_ms: Record<string, number>;
  skipped: Record<string, string>;
  held_back: { id: number; document: string; passages: number }[];
};
export type Checked = {
  quote: string;
  status: "exact" | "shortened" | "changed" | "not_found" | "held_back";
  places: { document: string; before: string; text: string; after: string; times: number }[];
  differences: { quote: string; document: string }[];
  left_out: string[];
};
export type CheckedDraft = {
  pieces: { text: string; checked: Checked | null }[];
  quotes: number;
  sentences_without_quote: number;
};
export type Request = {
  id: string;
  at: number;
  version: number;
  question: string;
  answer: string | null;
  status: Reply["status"];
  trace: Pick<Reply, "reason" | "timings_ms" | "skipped"> & { models: Record<string, string> };
};
export type Question = {
  id: number;
  question: string;
  answer: string | null;
  written_by: "you" | "model";
  used_to_choose: number;
};
export type Outcome = "right" | "refused" | "not_answered" | "wrong";
export type Score = Record<Outcome, number>;
export type Run = {
  id: number;
  version: number;
  documents_state: number;
  created: number;
  asked: number;
  counted: number;
  ms: number;
  score: Score;
};
export type Runs = { runs: Run[]; fresh: number | null };
export type Attempt = {
  question_id: number;
  question: string;
  expected: string | null;
  best: string | null;
  score: number | null;
  document: string | null;
  outcome: Outcome;
  ms: number;
  counts: number;
};
export type Suggestion = {
  documents_state: number;
  created: number;
  results: { name: string; switches: Switches; score: Score; points: number; ms: number }[];
};
export type Limit = {
  limit: 5 | 10 | 20;
  problem: string | null;
  answers?: number;
  wrong?: number;
  at_most?: number;
};
export type Job = {
  id: string;
  kind: "test" | "suggestion" | "questions" | "graph";
  state: "waiting" | "running" | "done" | "failed" | "cancelled";
  done: number;
  total: number;
  error: string | null;
};
export type Thing = { id: number; name: string; links: number };
export type Link = { source: number; relation: string; target: number };
export type Graph = {
  things: number;
  links: number;
  unread: number;
  calls: number;
  shown: { things: Thing[]; links: Link[] };
};
export type ThingLink = {
  source_id: number;
  source: string;
  relation: string;
  target_id: number;
  target: string;
  document: string;
  text: string;
};
export type About = {
  public: boolean;
  contact: string | null;
  keep_days: number | null;
  files: number;
  passages: number;
  providers: string[];
};
export type ModelChoice = { provider: string; model: string; api_key: string };

/** One position of the home page's picture, recorded from a real run. */
export type Recording = {
  question: string;
  reranked: boolean;
  found: number[];
  compared: number[];
  read: number[];
  proof: { position: number; before: string; answer: string; after: string } | null;
  best_text: string;
  seconds: number;
};
export type Sample = { key: string; lengths: number[]; recordings: Recording[] };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function call<T>(
  secret: string,
  path: string,
  { method, body }: { method?: string; body?: unknown } = {},
): Promise<T> {
  const file = body instanceof Blob;
  let reply: Response;
  try {
    reply = await fetch(`/v1${path}`, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: {
        ...(secret && { Authorization: `Bearer ${secret}` }),
        ...(body !== undefined && !file && { "Content-Type": "application/json" }),
      },
      body: file ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The server can't be reached. Check that it is running, then try again.");
  }
  if (reply.status === 204) return undefined as T;
  const found = await reply.json().catch(() => null);
  if (!reply.ok) throw new ApiError(reply.status, explain(found?.detail));
  return found as T;
}

/** The server explains itself in a sentence, or in a list when a field doesn't fit. */
function explain(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg.replace("Value error, ", "");
  return "Something went wrong on the server. Try again.";
}
