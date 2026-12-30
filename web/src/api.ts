export type Outcome = "right" | "refused" | "missed" | "wrong";
export type Allowed = 0.05 | 0.1 | 0.2 | null;

export interface Item {
  question: string;
  expected: string | null;
  answer: string | null;
  confidence: number;
  source: string | null;
  held_out: boolean;
  outcome: Outcome;
  text: string;
  quote: [number, number] | null;
}

/** One position of the dial, with what it did on questions it wasn't set on. */
export interface Setting {
  allowed: Allowed;
  answer_above: number;
  outcomes: Outcome[];
  score: Record<Outcome, number>;
  at_most: number;
  proved: boolean;
  needed: number | null;
}

export interface Method {
  method: string;
  label: string;
  first: number;
  top5: number;
  right: number;
}

export interface Report {
  made: number;
  method: string;
  allowed: Allowed;
  questions: number;
  dial: Setting[];
  methods: Method[];
  items: Item[];
}

export interface Doc {
  id: string;
  name: string;
  passages: number;
}

export interface Test {
  id: number;
  question: string;
  answer: string | null;
  own: number;
}

export interface Project {
  id: string;
  name: string;
  read_only: boolean;
  can_write: boolean;
  documents: Doc[];
  tests: Test[];
  report: Report | null;
}

export interface Source {
  number: number;
  document: string;
  text: string;
  position: number;
  ranks: { words?: number; meaning?: number; final: number };
}

export interface Reply {
  id: string;
  ms: number;
  method: string;
  status: "answered" | "refused";
  answer: string | null;
  style: "quote" | "written";
  quote: [number, number] | null;
  quoted_from: number | null;
  searched_wider: boolean;
  sources: Source[];
}

export interface Asked {
  id: string;
  at: number;
  question: string;
  answer: string | null;
  status: "answered" | "refused";
  ms: number;
  verdict: number | null;
}

export interface Places {
  places: [number, number, number][];
  titles: string[];
  title_of: number[];
}

/** The sample as it was when the site was built, so the page is never empty. */
export interface Sample {
  project: Project;
  map: Places;
  replies: Record<string, Reply>;
}

export const SERVER = import.meta.env.VITE_SERVER ?? (location.hostname.endsWith("github.io") ? "https://xzist09-praman.hf.space" : location.origin);
export const SAMPLE_KEY = "sample";
const WAIT = 180_000;

export class Problem extends Error {
  constructor(message: string, readonly code: number) {
    super(message);
  }
}

async function call<T>(key: string, path: string, method = "GET", body?: unknown): Promise<T> {
  const file = body instanceof Blob;
  let response;
  try {
    response = await fetch(SERVER + path, {
      method,
      headers: { Authorization: `Bearer ${key}`, ...(body && !file ? { "Content-Type": "application/json" } : {}) },
      body: file ? body : body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(WAIT),
    });
  } catch {
    throw new Problem("The free server is asleep or busy. Try again in a minute.", 0);
  }
  if (response.status === 204) return undefined as T;
  const content = await response.json().catch(() => null);
  if (response.ok) return content;
  throw new Problem(typeof content?.detail === "string" ? content.detail : "Something went wrong on the server. Try again in a minute.", response.status);
}

export const sample = (): Promise<Sample> => fetch("sample.json").then((r) => r.json());
export const wake = () => fetch(`${SERVER}/health`).catch(() => undefined);

export const api = (key: string) => ({
  project: () => call<Project>(key, "/v1/project"),
  remove: () => call<void>(key, "/v1/project", "DELETE"),
  map: () => call<Places>(key, "/v1/map"),
  upload: (file: File) => call<Doc>(key, `/v1/documents?name=${encodeURIComponent(file.name)}`, "POST", file),
  removeDocument: (id: string) => call<void>(key, `/v1/documents/${id}`, "DELETE"),
  ask: (question: string, style: Reply["style"]) => call<Reply>(key, "/v1/ask", "POST", { question, style }),
  requests: () => call<Asked[]>(key, "/v1/requests"),
  judge: (id: string, right: boolean) => call<void>(key, `/v1/requests/${id}/verdict`, "POST", { right }),
  writeTests: () => call<Test[]>(key, "/v1/tests/write", "POST"),
  addTest: (question: string, answer: string) => call<Test[]>(key, "/v1/tests", "POST", { question, answer }),
  removeTest: (id: number) => call<void>(key, `/v1/tests/${id}`, "DELETE"),
  score: () => call<Report>(key, "/v1/report", "POST"),
  turn: (allowed: Allowed) => call<Report>(key, "/v1/report", "PATCH", { allowed }),
});

export const create = (name: string) => call<{ id: string; name: string; key: string }>("", "/v1/projects", "POST", { name });
