import type { Reply } from "../api";
import { STEPS, time } from "./text";

const REFUSED: Record<NonNullable<Reply["reason"]>, string> = {
  no_proof: "None of the passages holds a good enough answer, so Praman doesn't guess.",
  nothing_found: "No passage matches this question.",
  search_skipped: "The searches that are switched on can't work for this question.",
};

export function Proof(props: { before: string; answer: string; after: string }) {
  return (
    <p dir="auto" className="whitespace-pre-line">
      {props.before}
      <mark>{props.answer}</mark>
      {props.after}
    </p>
  );
}

/** One reply: the answer, the words that prove it, and what each step did. */
export function Answer({ reply }: { reply: Reply }) {
  const { proof } = reply;
  const others = reply.sources.filter((_, i) => i + 1 !== proof?.source);
  return (
    <article className="enter space-y-6">
      <div>
        <p className="text-[13px] text-soft">{reply.answer ? "Answer" : "Refused"}</p>
        <p dir="auto" className="mt-1 text-2xl font-semibold tracking-tight">
          {reply.answer ?? "I couldn't find this in the documents."}
        </p>
        {reply.reason && <p className="mt-2 max-w-prose text-sm text-soft">{REFUSED[reply.reason]}</p>}
      </div>
      {proof && reply.answer && (
        <section aria-label="Proof" className="sweep rounded-xl border border-line p-5">
          <SourceLine source={reply.sources[proof.source - 1]} />
          <Proof before={proof.before} answer={reply.answer} after={proof.after} />
        </section>
      )}
      <Trace reply={reply} />
      {others.length > 0 && (
        <details className="group rounded-xl border border-line">
          <summary className="px-5 py-3.5 text-sm font-medium">
            {proof ? "Other passages it read" : "Passages it read"} ({others.length})
          </summary>
          <ol className="divide-y divide-line border-t border-line">
            {others.map((source) => (
              <li key={source.text} className="p-5 text-sm leading-relaxed">
                <SourceLine source={source} />
                <p dir="auto" className="whitespace-pre-line">
                  {source.text}
                </p>
              </li>
            ))}
          </ol>
        </details>
      )}
    </article>
  );
}

function SourceLine({ source }: { source: Reply["sources"][number] }) {
  const found = Object.entries(source.ranks).filter(([name]) => name !== "final");
  return (
    <p className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-soft">
      <span className="font-medium text-ink">{source.document}</span>
      {found.map(([name, rank]) => (
        <span key={name}>
          {STEPS[name]}: place {rank}
        </span>
      ))}
    </p>
  );
}

function Trace({ reply }: { reply: Pick<Reply, "timings_ms" | "skipped" | "version"> }) {
  const steps = Object.entries(reply.timings_ms);
  const total = steps.reduce((sum, [, ms]) => sum + ms, 0);
  return (
    <section aria-label="Steps" className="text-sm">
      <p className="mb-2 text-[13px] text-soft">
        Version {reply.version}, {time(total)} in total
      </p>
      <ul className="divide-y divide-line border-y border-line">
        {steps.map(([name, ms]) => (
          <li key={name} className="flex justify-between gap-4 py-2">
            <span>{STEPS[name]}</span>
            <span className="font-mono text-[13px] tabular-nums">{time(ms)}</span>
          </li>
        ))}
        {Object.entries(reply.skipped).map(([name, why]) => (
          <li key={name} className="flex justify-between gap-4 py-2 text-soft">
            <span className="shrink-0">{STEPS[name]}</span>
            <span className="text-right text-[13px]">Not run. {why}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
