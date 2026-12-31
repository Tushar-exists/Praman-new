import { useEffect, useRef } from "react";
import { call, type Job } from "../api";
import { useData } from "../data";
import { Button } from "../ui/basics";
import { useProject } from "./Shell";

const NAMES: Record<Job["kind"], string> = {
  test: "Running the test",
  suggestion: "Comparing settings",
  questions: "Writing questions",
  graph: "Building the graph",
};

export type Jobs = {
  running?: Job;
  last?: Job;
  start: (path: string, body?: unknown) => Promise<void>;
  /** Grows each time a job ends, so that a page can load its data again. */
  ended: number;
};

export function useJobs(secret: string): Jobs {
  const { data = [], reload } = useData<Job[]>(secret, "/jobs");
  const last = data.at(-1);
  const running = last?.state === "waiting" || last?.state === "running" ? last : undefined;
  const ended = data.length - (running ? 1 : 0);
  const busy = running !== undefined;
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(reload, 1500);
    return () => clearInterval(timer);
  }, [busy, reload]);
  return {
    running,
    last,
    ended,
    async start(path, body = {}) {
      await call(secret, path, { body });
      await reload();
    },
  };
}

/** Loads a page's data again when a job ends. */
export function useAfterJob(reload: () => void): void {
  const { ended } = useProject().jobs;
  const seen = useRef(ended);
  useEffect(() => {
    if (seen.current !== ended) reload();
    seen.current = ended;
  }, [ended, reload]);
}

export function JobBar() {
  const { jobs, secret } = useProject();
  const { running, last } = jobs;
  if (!running && last?.state !== "failed") return null;
  if (!running) {
    return (
      <p role="alert" className="text-[13px] text-alarm max-lg:pb-3 lg:mt-auto">
        {NAMES[last!.kind]} stopped. {last!.error}
      </p>
    );
  }
  return (
    <div role="status" className="rounded-lg border border-line bg-white p-3 text-[13px] max-lg:mb-3 lg:mt-auto">
      <p className="flex justify-between font-medium">
        {NAMES[running.kind]}
        <span className="font-mono tabular-nums">
          {running.done}/{running.total}
        </span>
      </p>
      <progress value={running.done} max={running.total} className="sr-only" />
      <div aria-hidden className="my-2 h-1 overflow-hidden rounded-full bg-ink/10">
        <div
          className="h-full origin-left bg-ink transition-transform duration-700"
          style={{ transform: `scaleX(${running.done / running.total})` }}
        />
      </div>
      <div className="flex items-center justify-between">
        <span className="text-soft">{running.state === "waiting" ? "Waiting for its turn" : "You can leave this page"}</span>
        <Button kind="bare" className="!h-6" onClick={() => call(secret, `/jobs/${running.id}`, { method: "DELETE" })}>
          Stop
        </Button>
      </div>
    </div>
  );
}
