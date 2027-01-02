import type { Switches } from "../api";
import { STEPS } from "./text";

/** The search as it is set now: every step in its order. A step that is off is only an outline. */
export function Pipeline({ settings: s }: { settings: Switches }) {
  const searches = [s.words, s.meaning, s.graph, s.outline].filter(Boolean).length;
  return (
    <div tabIndex={0} role="group" aria-label="Steps of the search" className="relative flex items-stretch overflow-x-auto pb-1">
      <ol className="flex flex-col justify-center gap-2" aria-label="Searches">
        <Step name="words" on={s.words} />
        <Step name="meaning" on={s.meaning} />
        <Step name="graph" on={s.graph} more={s.graph ? `${s.graph_steps} step${s.graph_steps === 1 ? "" : "s"}` : ""} />
        <Step name="outline" on={s.outline} />
      </ol>
      <span aria-hidden className="my-4 w-3 shrink-0 rounded-r-lg border-y border-r border-ink/20" />
      <Wire />
      <ol className="flex items-center" aria-label="After the search">
        <Step name="fuse" on={searches > 1} />
        <Wire />
        <Step name="rerank" on={s.rerank} more={s.rerank ? `top ${s.compare}` : ""} />
        <Wire />
        <Step name="second_look" on={s.second_look} />
        <Wire />
        <Step name="read" on more={s.limit ? `max ${s.limit}% wrong` : ""} />
      </ol>
    </div>
  );
}

const Wire = () => <span aria-hidden className="my-auto h-px w-4 shrink-0 bg-ink/20" />;

function Step({ name, on, more }: { name: string; on: boolean; more?: string }) {
  return (
    <li
      className={`flex h-9 shrink-0 items-center gap-2 rounded-lg border px-3 text-[13px] whitespace-nowrap transition-colors duration-300 ${
        on ? "border-ink/15 bg-white font-medium shadow-lift" : "border-dashed border-ink/25 text-soft"
      }`}
    >
      <span aria-hidden className={`size-1.5 rounded-full ${on ? "bg-ink" : "border border-ink/30"}`} />
      {STEPS[name]}
      {more && <span className="font-normal text-soft">{more}</span>}
      {!on && <span className="sr-only">is off</span>}
    </li>
  );
}
