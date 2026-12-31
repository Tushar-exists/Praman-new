import { X } from "lucide-react";
import { useState } from "react";
import type { Attempt, Outcome, Score } from "../api";
import { OUTCOMES } from "./text";

/** Only wrong answers get a colour, and a cross for those who can't see it. */
export const SHADES: Record<Outcome, string> = {
  right: "bg-ink",
  refused: "bg-ink/45",
  not_answered: "bg-ink/12",
  wrong: "bg-alarm",
};
const ORDER = Object.keys(OUTCOMES) as Outcome[];

export function Mark({ outcome }: { outcome: Outcome }) {
  return (
    <span aria-hidden className={`grid size-3 shrink-0 place-items-center rounded-[4px] ${SHADES[outcome]}`}>
      {outcome === "wrong" && <X className="size-2.5 text-white" strokeWidth={3.5} />}
    </span>
  );
}

/** Every test question is one cell. Pointing at a cell shows its question. */
export function Cells({ attempts, choose }: { attempts: Attempt[]; choose?: (id: number) => void }) {
  const sorted = [...attempts].sort((a, b) => ORDER.indexOf(a.outcome) - ORDER.indexOf(b.outcome));
  const [at, setAt] = useState<Attempt>();
  return (
    <div onPointerLeave={() => setAt(undefined)}>
      <ul className="flex flex-wrap gap-1" aria-label="Every test question">
        {sorted.map((attempt, i) => (
          <li key={attempt.question_id} className="enter" style={{ animationDelay: `${i * 8}ms` }}>
            <button
              type="button"
              aria-label={`${OUTCOMES[attempt.outcome].name}: ${attempt.question}`}
              onPointerEnter={() => setAt(attempt)}
              onFocus={() => setAt(attempt)}
              onClick={() => choose?.(attempt.question_id)}
              className={`grid size-6 place-items-center rounded-md transition-transform hover:scale-110 ${SHADES[attempt.outcome]}`}
            >
              {attempt.outcome === "wrong" && <X className="size-3.5 text-white" strokeWidth={3} aria-hidden />}
            </button>
          </li>
        ))}
      </ul>
      <p dir="auto" className="mt-3 h-5 truncate text-[13px] text-soft" aria-hidden>
        {at ? at.question : "Each square is one question. Point at one to read it."}
      </p>
    </div>
  );
}

export function Legend({ score }: { score: Score }) {
  return (
    <dl className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
      {ORDER.map((outcome) => (
        <div key={outcome} title={OUTCOMES[outcome].about} className="flex items-center gap-2">
          <dt className="flex items-center gap-2 text-soft">
            <Mark outcome={outcome} />
            {OUTCOMES[outcome].name}
          </dt>
          <dd className="font-semibold tabular-nums">{score[outcome]}</dd>
        </div>
      ))}
    </dl>
  );
}
