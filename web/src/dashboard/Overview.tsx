import { ArrowRight, Settings2 } from "lucide-react";
import type { Doc, Question, Request, Runs, Version } from "../api";
import { useAction, useData } from "../data";
import { go, to } from "../router";
import { Alarm, Button, Empty, look, Panel, Ready } from "../ui/basics";
import { Pipeline } from "../ui/Pipeline";
import { RunScore } from "../ui/Score";
import { count, time, when } from "../ui/text";
import { useAfterJob } from "./jobs";
import { useProject } from "./Shell";

export function Overview() {
  const { secret, info, readOnly, openSettings } = useProject();
  const versions = useData<Version[]>(secret, "/versions");
  const documents = useData<Doc[]>(secret, "/documents");
  return (
    <div className="space-y-5">
      <Ready from={documents}>
        {(found) =>
          found.length ? (
            <div className="grid gap-5 lg:grid-cols-[1fr_18rem]">
              <Quality />
              <Knowledge documents={found} />
            </div>
          ) : (
            <Panel>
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
            </Panel>
          )
        }
      </Ready>
      <Panel
        title={`How version ${info.data!.active_version} searches`}
        action={
          <Button onClick={openSettings}>
            <Settings2 className="size-3.5" aria-hidden />
            {readOnly ? "See the switches" : "Change"}
          </Button>
        }
      >
        <Ready from={versions}>
          {(all) => <Pipeline settings={all.find((version) => version.active)!.settings} />}
        </Ready>
      </Panel>
      {!readOnly && <Recent />}
    </div>
  );
}

function Knowledge({ documents }: { documents: Doc[] }) {
  const passages = documents.reduce((sum, one) => sum + one.passages, 0);
  const held = documents.reduce((sum, one) => sum + (one.trusted ? 0 : one.orders), 0);
  return (
    <Panel title="Knowledge" action={<More to="/app/documents" label="All documents" />} className="flex flex-col">
      <p className="text-[2.5rem] leading-none font-semibold tracking-[-0.045em]">{passages.toLocaleString()}</p>
      <p className="mt-2 text-sm text-soft">passages in {count(documents.length, "document")}</p>
      <ul className="mt-6 space-y-2.5 text-[13px]">
        {documents.slice(0, 6).map((one) => (
          <li key={one.id} className="flex justify-between gap-4">
            <span className="truncate font-medium">{one.name}</span>
            <span className="text-soft tabular-nums">{one.passages}</span>
          </li>
        ))}
      </ul>
      {held > 0 && (
        <p className="mt-5 text-[13px] font-medium">{count(held, "passage")} held back: may give orders to the AI.</p>
      )}
    </Panel>
  );
}

const More = (props: { to: string; label: string }) => (
  <a {...to(props.to)} className={look("bare")}>
    {props.label} <ArrowRight className="size-3.5" aria-hidden />
  </a>
);

/** The score of the active version, but only while it still holds. An old one is never shown. */
function Quality() {
  const { secret, readOnly, jobs } = useProject();
  const runs = useData<Runs>(secret, "/runs");
  const questions = useData<Question[]>(secret, "/questions");
  const { busy, error, run } = useAction();
  useAfterJob(runs.reload);
  return (
    <Panel title="Quality" action={<More to="/app/evals" label="Every question" />}>
      <Ready from={runs}>
        {({ runs: all, fresh }) => {
          const current = all.find((one) => one.id === fresh);
          if (current) return <RunScore secret={secret} run={current} choose={() => go("/app/evals")} />;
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
    </Panel>
  );
}

function Recent() {
  const { secret } = useProject();
  const requests = useData<Request[]>(secret, "/requests");
  return (
    <Panel title="Recent questions" flush>
      <Ready from={requests}>
        {(all) =>
          all.length === 0 ? (
            <Empty title="No questions yet">Questions from this site, the API and AI tools appear here.</Empty>
          ) : (
            <ul className="divide-y divide-ink/8 text-[13px]">
              {all.slice(0, 12).map((one) => (
                <li
                  key={one.id}
                  className="grid items-center gap-x-6 gap-y-0.5 px-5 py-3 sm:grid-cols-[1.2fr_1fr_auto]"
                >
                  <p dir="auto" className="truncate font-medium">
                    {one.question}
                  </p>
                  <p dir="auto" className={`truncate ${one.answer ? "" : "text-soft"}`}>
                    {one.answer ?? "Refused"}
                  </p>
                  <p className="text-soft tabular-nums">
                    v{one.version} · {time(Object.values(one.trace.timings_ms).reduce((a, b) => a + b, 0))} ·{" "}
                    {when(one.at)}
                  </p>
                </li>
              ))}
            </ul>
          )
        }
      </Ready>
    </Panel>
  );
}
