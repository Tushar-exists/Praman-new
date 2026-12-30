import { ArrowRight, Settings2 } from "lucide-react";
import type { Doc, Request, Runs, Version } from "../api";
import { useAction, useData } from "../data";
import { to } from "../router";
import { Alarm, Button, Empty, look, Ready } from "../ui/basics";
import { count, inWords, time, when } from "../ui/text";
import { useAfterJob } from "./jobs";
import { ScoreBar } from "./ScoreBar";
import { useProject } from "./Shell";

export function Overview() {
  const { secret, info, readOnly, openSettings } = useProject();
  const versions = useData<Version[]>(secret, "/versions");
  const documents = useData<Doc[]>(secret, "/documents");
  return (
    <div className="space-y-10">
      <Ready from={documents}>
        {(found) => (found.length ? <Scores /> : <FirstStep />)}
      </Ready>
      <section>
        <h2 className="mb-3 text-base font-semibold">Settings</h2>
        <Ready from={versions}>
          {(all) => {
            const active = all.find((version) => version.number === info.data!.active_version)!;
            return (
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line p-4">
                <p className="text-sm">
                  <span className="mr-3 font-mono text-[13px]">v{active.number}</span>
                  {inWords(active.settings)}
                </p>
                <Button onClick={openSettings}>
                  <Settings2 className="size-4" aria-hidden />
                  {readOnly ? "See the switches" : "Change"}
                </Button>
              </div>
            );
          }}
        </Ready>
      </section>
      {!readOnly && <Recent />}
    </div>
  );
}

function FirstStep() {
  return (
    <Empty
      title="Start with a document"
      action={
        <a {...to("/app/documents")} className={look("main")}>
          Add a document
        </a>
      }
    >
      Upload a PDF, text or Markdown file. Then ask it something you know the answer to.
    </Empty>
  );
}

/** The score of the active version, but only while it still holds. An old one is never shown. */
function Scores() {
  const { secret, readOnly, jobs } = useProject();
  const runs = useData<Runs>(secret, "/runs");
  const questions = useData<unknown[]>(secret, "/questions");
  const { busy, error, run } = useAction();
  useAfterJob(runs.reload);
  return (
    <Ready from={runs}>
      {({ runs: all, fresh }) => {
        const current = all.find((one) => one.id === fresh);
        if (current) {
          return (
            <section>
              <div className="mb-4 flex items-baseline justify-between gap-4">
                <h2 className="text-base font-semibold">How often it is right</h2>
                <a {...to("/app/evals")} className="flex items-center gap-1 text-sm text-soft hover:text-ink">
                  Every question <ArrowRight className="size-3.5" aria-hidden />
                </a>
              </div>
              <ScoreBar run={current} />
            </section>
          );
        }
        if (!questions.data?.length) {
          return (
            <Empty
              title="Not tested yet"
              action={
                <a {...to("/app/evals")} className={look("main")}>
                  Add test questions
                </a>
              }
            >
              Write a few questions with their answers, and see how often this project is right.
            </Empty>
          );
        }
        return (
          <Empty
            title={all.length ? "Not tested since you changed this" : "Not tested yet"}
            action={
              !readOnly && (
                <Button
                  kind="main"
                  busy={busy}
                  disabled={Boolean(jobs.running)}
                  onClick={() => run(() => jobs.start("/runs"))}
                >
                  Run test
                </Button>
              )
            }
          >
            {all.length
              ? "The settings or the documents are different now, so the old score no longer holds."
              : `${count(questions.data.length, "question")} ready.`}
            <Alarm>{error}</Alarm>
          </Empty>
        );
      }}
    </Ready>
  );
}

function Recent() {
  const { secret } = useProject();
  const requests = useData<Request[]>(secret, "/requests");
  return (
    <section>
      <h2 className="mb-3 text-base font-semibold">Recent questions</h2>
      <Ready from={requests}>
        {(all) =>
          all.length === 0 ? (
            <Empty title="No questions yet">Questions from this site, the API and AI tools appear here.</Empty>
          ) : (
            <ul className="divide-y divide-line border-y border-line">
              {all.slice(0, 12).map((one) => (
                <li key={one.id} className="grid gap-x-6 gap-y-1 py-3 text-sm sm:grid-cols-[1fr_auto]">
                  <p dir="auto" className="font-medium">
                    {one.question}
                  </p>
                  <p className="text-[13px] text-soft sm:text-right">
                    v{one.version}, {time(Object.values(one.trace.timings_ms).reduce((a, b) => a + b, 0))}
                  </p>
                  <p dir="auto" className="text-soft">
                    {one.answer ?? "Refused"}
                  </p>
                  <p className="text-[13px] text-soft sm:text-right">{when(one.at)}</p>
                </li>
              ))}
            </ul>
          )
        }
      </Ready>
    </section>
  );
}
