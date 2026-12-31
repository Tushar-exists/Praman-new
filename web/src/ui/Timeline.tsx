import type { Reply } from "../api";
import { STEPS, time } from "./text";

/** What each step of one answer did, and when. The bars share one scale. */
export function Timeline({ reply }: { reply: Pick<Reply, "timings_ms" | "skipped"> }) {
  const steps = Object.entries(reply.timings_ms);
  const total = steps.reduce((sum, [, ms]) => sum + ms, 0) || 1;
  let before = 0;
  return (
    <ol className="space-y-3">
      {steps.map(([name, ms], i) => {
        const from = before;
        before += ms;
        return (
          <li key={name}>
            <p className="flex justify-between gap-3 text-[13px]">
              <span className="font-medium">{STEPS[name] ?? name}</span>
              <span className="font-mono text-xs text-soft tabular-nums">{time(ms)}</span>
            </p>
            <div aria-hidden className="mt-1.5 h-1.5 rounded-full bg-ink/6">
              <div
                className="grow h-full min-w-1.5 rounded-full bg-ink"
                style={{
                  marginLeft: `${Math.min(98, (from / total) * 100)}%`,
                  width: `${(ms / total) * 100}%`,
                  animationDelay: `${i * 90}ms`,
                }}
              />
            </div>
          </li>
        );
      })}
      {Object.entries(reply.skipped).map(([name, why]) => (
        <li key={name} className="text-[13px] text-soft">
          <span className="font-medium">{STEPS[name] ?? name}</span> didn't run. {why}
        </li>
      ))}
    </ol>
  );
}
