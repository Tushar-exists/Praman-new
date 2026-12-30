import type { Outcome, Run } from "../api";
import { count, OUTCOMES, time } from "../ui/text";

/** Shades, not colours: yellow belongs to proof. Wrong is black, because it matters most. */
export const SHADES: Record<Outcome, string> = {
  right: "bg-ink/20",
  refused: "bg-ink/10",
  not_answered: "bg-white ring-1 ring-inset ring-ink/25",
  wrong: "bg-ink",
};

export function ScoreBar({ run }: { run: Run }) {
  const outcomes = Object.entries(OUTCOMES) as [Outcome, (typeof OUTCOMES)[Outcome]][];
  const { right, wrong, refused, not_answered } = run.score;
  return (
    <div>
      <dl className="grid grid-cols-2 border-y border-line sm:grid-cols-4 sm:divide-x sm:divide-line">
        {outcomes.map(([outcome, { name, about }]) => (
          <div key={outcome} className="py-5 pr-4 sm:not-first:pl-5">
            <dt className="flex items-center gap-2 text-sm text-soft" title={about}>
              <span className={`size-2.5 rounded-[3px] ${SHADES[outcome]}`} aria-hidden />
              {name}
            </dt>
            <dd className="mt-1 text-4xl font-semibold tracking-tight">{run.score[outcome]}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 flex h-2.5 gap-0.5" aria-hidden>
        {outcomes.map(
          ([outcome]) =>
            run.score[outcome] > 0 && (
              <div key={outcome} className={`rounded-[3px] ${SHADES[outcome]}`} style={{ flexGrow: run.score[outcome] }} />
            ),
        )}
      </div>
      <p className="mt-4 text-[15px]">
        It answered {right + wrong} times: {right} right, {wrong} wrong. It stayed silent {refused + not_answered} times:{" "}
        {refused} rightly, and {not_answered} when it should have answered.
      </p>
      <p className="mt-2 text-[13px] text-soft">
        {count(run.counted, "question")} on version {run.version}, {time(run.ms)} for each.
        {run.asked > run.counted &&
          ` ${count(run.asked - run.counted, "more question")} helped to choose settings, so they don't count.`}
      </p>
    </div>
  );
}
