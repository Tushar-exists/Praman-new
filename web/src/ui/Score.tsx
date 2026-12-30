import type { Attempt, Run } from "../api";
import { useData } from "../data";
import { Ready } from "./basics";
import { Cells, Legend } from "./Cells";
import { count, time } from "./text";

const ENOUGH = 20; // below this, one lucky answer moves the score by more than 5 points

/** One test run: how many of the given answers were right, and what happened to every question. */
export function RunScore(props: { secret: string; run: Run; choose?: (question: number) => void }) {
  const { run } = props;
  const attempts = useData<Attempt[]>(props.secret, `/runs/${run.id}`);
  const few = run.counted < ENOUGH;
  const { right, wrong, refused, not_answered } = run.score;
  return (
    <div className="space-y-6">
      <div>
        <p className={few ? "text-xl font-semibold tracking-tight" : "text-[2.5rem] leading-none font-semibold tracking-[-0.045em]"}>
          {right} <span className="text-ink/35">of {right + wrong}</span>
        </p>
        <p className="mt-2 max-w-lg text-sm text-soft">
          answers were right. It stayed silent {count(refused + not_answered, "time")}: {refused} rightly, and{" "}
          {not_answered} when it should have answered.
        </p>
        {few && (
          <p className="mt-2 text-sm font-medium">Too few questions to judge by. Add {ENOUGH - run.counted} more.</p>
        )}
      </div>
      <Ready from={attempts}>
        {(all) => <Cells attempts={all.filter((one) => one.counts)} choose={props.choose} />}
      </Ready>
      <Legend score={run.score} />
      <p className="text-[13px] text-soft">
        {count(run.counted, "question")} on version {run.version}, {time(run.ms)} each.
        {run.asked > run.counted &&
          ` ${count(run.asked - run.counted, "more question")} helped to choose settings, so they don't count.`}
      </p>
    </div>
  );
}
