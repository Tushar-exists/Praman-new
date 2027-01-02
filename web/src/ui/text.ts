import type { Outcome, Settings, Switches } from "../api";

const DATE = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
export const when = (seconds: number) => DATE.format(seconds * 1000);

const AGO = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
const DAY = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
/** "2 minutes ago" for today and yesterday, and a date for anything older. */
export function ago(seconds: number): string {
  const past = Date.now() / 1000 - seconds;
  if (past < 60) return AGO.format(0, "minute");
  if (past < 3600) return AGO.format(-Math.floor(past / 60), "minute");
  if (past < 86400) return AGO.format(-Math.floor(past / 3600), "hour");
  if (past < 2 * 86400) return AGO.format(-1, "day");
  return DAY.format(seconds * 1000);
}

export const time = (ms: number) => (ms < 1000 ? `${Math.max(1, Math.round(ms))} ms` : `${(ms / 1000).toFixed(1)} s`);

export const count = (n: number, one: string, many = `${one}s`) =>
  `${n.toLocaleString()} ${n === 1 ? one : many}`;

export const STEPS: Record<string, string> = {
  words: "Word search",
  meaning: "Meaning search",
  graph: "Knowledge graph",
  outline: "Outline search",
  fuse: "Rank fusion",
  rerank: "Reranking",
  second_look: "Second look",
  read: "Reading",
};

export const OUTCOMES: Record<Outcome, { name: string; about: string }> = {
  right: { name: "Right", about: "The answer matched the expected one." },
  refused: { name: "Rightly refused", about: "The documents don't have the answer, and it said so." },
  not_answered: { name: "Not answered", about: "The documents have the answer, but it stayed silent." },
  wrong: { name: "Wrong", about: "It gave an answer that was not right." },
};

/** The settings in one line. */
export function inWords(s: Switches): string {
  const searches = [
    s.words && "word search",
    s.meaning && "meaning search",
    s.graph && `knowledge graph (${s.graph_steps === 1 ? "1 step" : "2 steps"})`,
    s.outline && "outline search",
  ].filter(Boolean);
  const after = [
    s.rerank && `reranking of ${s.compare}`,
    s.second_look && "second look",
    s.limit && `at most ${s.limit}% wrong`,
  ].filter(Boolean);
  const line = [searches.join(" + "), ...after].join(", ");
  return line[0].toUpperCase() + line.slice(1);
}

/** What changed between two versions. */
export function changes(now: Settings, before: Settings): string[] {
  const names: [keyof Switches, string][] = [
    ["words", "Word search"],
    ["meaning", "Meaning search"],
    ["graph", "Knowledge graph"],
    ["outline", "Outline search"],
    ["rerank", "Reranking"],
    ["second_look", "Second look"],
  ];
  const found = names
    .filter(([name]) => now[name] !== before[name])
    .map(([name, label]) => `${label} ${now[name] ? "on" : "off"}`);
  if (now.rerank && now.compare !== before.compare) found.push(`Compares ${now.compare}`);
  if (now.graph && now.graph_steps !== before.graph_steps) found.push(`Graph steps: ${now.graph_steps}`);
  if (now.limit !== before.limit) found.push(now.limit ? `Limit ${now.limit}%` : "Limit off");
  if (now.format !== before.format) found.push("Newer way to join and judge");
  return found;
}
