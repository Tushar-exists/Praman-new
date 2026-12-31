import { FileText } from "lucide-react";
import type { ReactNode } from "react";
import type { Reply } from "../api";
import { to } from "../router";
import { Panel } from "./basics";
import { count, STEPS, time } from "./text";
import { Timeline } from "./Timeline";

const REFUSED: Record<NonNullable<Reply["reason"]>, string> = {
  no_proof: "None of the passages holds a good enough answer, so Praman doesn't guess.",
  nothing_found: "No passage matches this question.",
  search_skipped: "The searches that are switched on can't work for this question.",
};

/** One reply: the answer, the page that proves it, and what each step did. */
export function Answer({ reply, children }: { reply: Reply; children?: ReactNode }) {
  const { proof } = reply;
  const closest = proof ? undefined : reply.sources[0];
  const others = reply.sources.filter((_, i) => i + 1 !== (proof?.source ?? 1));
  const total = Object.values(reply.timings_ms).reduce((sum, ms) => sum + ms, 0);
  return (
    <article className="enter grid items-start gap-5 lg:grid-cols-[1fr_17rem]">
      <div className="min-w-0 space-y-5">
        <header className="px-1 py-2">
          <p dir="auto" className="text-3xl leading-tight font-semibold tracking-[-0.03em] break-words">
            {reply.answer ?? "I couldn't find this in the documents."}
          </p>
          {reply.reason && <p className="mt-2 max-w-prose text-sm text-soft">{REFUSED[reply.reason]}</p>}
          {!reply.answer && reply.held_back?.map((one) => <HeldBack key={one.id} {...one} />)}
          {children}
        </header>
        {proof && reply.answer && (
          <section
            aria-label="Proof"
            className="sweep rounded-xl border border-ink/8 bg-white px-6 py-7 shadow-sheet sm:px-10 sm:py-9"
          >
            <SourceLine source={reply.sources[proof.source - 1]} />
            <p dir="auto" className="text-[15px] leading-7 whitespace-pre-line text-ink/70">
              {proof.before}
              <mark className="text-ink">{reply.answer}</mark>
              {proof.after}
            </p>
          </section>
        )}
        {closest && (
          <Panel title="The closest passage, but not an answer">
            <SourceLine source={closest} />
            <p dir="auto" className="text-sm leading-6 whitespace-pre-line text-ink/70">
              {closest.text}
            </p>
          </Panel>
        )}
        {others.length > 0 && (
          <Panel title="Also read" flush>
            <ul className="divide-y divide-ink/8">
              {others.map((source) => (
                <li key={source.text}>
                  <details className="group px-5 py-3.5 text-[13px]">
                    <summary className="list-none [&::-webkit-details-marker]:hidden">
                      <span dir="auto" className="line-clamp-2 text-soft group-open:hidden">
                        {source.text}
                      </span>
                      <span className="hidden font-medium group-open:inline">Close</span>
                    </summary>
                    <div className="mt-3">
                      <SourceLine source={source} />
                      <p dir="auto" className="leading-6 whitespace-pre-line">
                        {source.text}
                      </p>
                    </div>
                  </details>
                </li>
              ))}
            </ul>
          </Panel>
        )}
      </div>
      <Panel title="How it got there" className="lg:sticky lg:top-20">
        <Timeline reply={reply} />
        {reply.confidence !== null && (
          <div className="mt-4 border-t border-ink/8 pt-3 text-[13px]">
            <p className="flex justify-between">
              <span className="font-medium">Confidence</span>
              <span className="font-mono text-xs tabular-nums">{Math.round(reply.confidence * 100)}%</span>
            </p>
            <p className="mt-1 text-soft">
              {proof ? "The estimated chance that this is right." : "The best try was too unlikely to be right."}
            </p>
          </div>
        )}
        <p className="mt-4 flex justify-between border-t border-ink/8 pt-3 text-[13px]">
          <span className="text-soft">Version {reply.version}</span>
          <span className="font-mono text-xs font-medium tabular-nums">{time(total)}</span>
        </p>
      </Panel>
    </article>
  );
}

/** A refusal can come from a passage that was never searched. Then the reader must know it. */
const HeldBack = ({ document, passages }: Reply["held_back"][number]) => (
  <p className="mt-2 max-w-prose text-sm">
    {count(passages, "passage")} of <span className="font-medium">{document}</span>{" "}
    {passages === 1 ? "was" : "were"} not searched, because {passages === 1 ? "it" : "they"} may hold orders for the
    AI.{" "}
    <a {...to("/app/documents")} className="font-medium underline decoration-ink/25 underline-offset-4 hover:decoration-ink">
      Read and decide
    </a>
  </p>
);

function SourceLine({ source }: { source: Reply["sources"][number] }) {
  const found = Object.entries(source.ranks).filter(([name]) => name !== "final");
  return (
    <p className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-soft">
      <FileText className="-mr-1 size-3.5" aria-hidden />
      <span className="font-medium text-ink">{source.document}</span>
      {found.map(([name, rank]) => (
        <span key={name}>
          {STEPS[name] ?? name} #{rank}
        </span>
      ))}
    </p>
  );
}
