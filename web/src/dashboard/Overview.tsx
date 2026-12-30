import { ArrowRight, Settings2 } from "lucide-react";
import { useState } from "react";
import type { Doc, Question, Reply, Request, Runs, Version } from "../api";
import { useAction, useData } from "../data";
import { go, to } from "../router";
import { Ago, Alarm, Button, Dialog, Empty, look, Panel, Ready } from "../ui/basics";
import { Answer } from "../ui/Answer";
import { Pipeline } from "../ui/Pipeline";
import { RunScore } from "../ui/Score";
import { count, time } from "../ui/text";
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
            <>
              <Knowledge documents={found} />
              <Quality />
            </>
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
                Upload a PDF, Word, text or Markdown file. Then ask it something you know the answer to.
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
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1 text-[13px]">
      <p>
        <span className="font-semibold">{count(passages, "passage")}</span>{" "}
        <span className="text-soft">
          in {count(documents.length, "document")}, changed{" "}
          <Ago at={Math.max(...documents.map((one) => one.created))} />
        </span>
      </p>
      {held > 0 && <p className="font-medium">{count(held, "passage")} held back: may give orders to the AI</p>}
      <div className="ml-auto">
        <More to="/app/documents" label="All documents" />
      </div>
    </div>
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
  const [open, setOpen] = useState<Request>();
  return (
    <Panel title="Recent questions" flush>
      <Ready from={requests}>
        {(all) =>
          all.length === 0 ? (
            <Empty title="No questions yet">Questions from this site, the API and AI tools appear here.</Empty>
          ) : (
            <ul className="divide-y divide-ink/8 text-[13px]">
              {all.slice(0, 12).map((one) => (
                <li key={one.id}>
                  <button
                    type="button"
                    onClick={() => setOpen(one)}
                    className="grid w-full items-center gap-x-6 gap-y-0.5 px-5 py-3 text-left transition-colors hover:bg-ink/3 sm:grid-cols-[1.2fr_1fr_auto]"
                  >
                  <span dir="auto" className="truncate font-medium">
                    {one.question}
                  </span>
                  <span dir="auto" className={`truncate ${one.answer ? "" : "text-soft"}`}>
                    {one.answer ?? "Refused"}
                  </span>
                  <span className="text-soft tabular-nums">
                    v{one.version} · {time(Object.values(one.trace.timings_ms).reduce((a, b) => a + b, 0))} ·{" "}
                    <Ago at={one.at} />
                  </span>
                  </button>
                </li>
              ))}
            </ul>
          )
        }
      </Ready>
      {open && (
        <Dialog title={open.question} size="film" close={() => setOpen(undefined)}>
          <Saved id={open.id} />
        </Dialog>
      )}
    </Panel>
  );
}

/** An earlier reply, exactly as it was given. */
function Saved({ id }: { id: string }) {
  const { secret } = useProject();
  const reply = useData<Reply>(secret, `/requests/${id}`);
  return <Ready from={reply}>{(found) => <Answer reply={found} />}</Ready>;
}
