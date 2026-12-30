import { ArrowRight, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { type Attempt, call, type Outcome, type Question, type Run, type Runs } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, Dialog, Empty, FIELD, Label, Ready, Tabs } from "../ui/basics";
import { count, OUTCOMES, time, when } from "../ui/text";
import { useAfterJob } from "./jobs";
import { ModelForm } from "./ModelForm";
import { ScoreBar, SHADES } from "./ScoreBar";
import { useProject } from "./Shell";

const VIEWS = ["Results", "Questions"] as const;

export function Evals() {
  const { secret, readOnly, jobs } = useProject();
  const [view, setView] = useState<(typeof VIEWS)[number]>("Results");
  const questions = useData<Question[]>(secret, "/questions");
  const runs = useData<Runs>(secret, "/runs");
  const { busy, error, run } = useAction();
  useAfterJob(runs.reload);
  useAfterJob(questions.reload);

  return (
    <Ready from={questions}>
      {(all) =>
        all.length === 0 && !runs.data?.runs.length ? (
          <Empty title="How would you know it works?" action={<AddButtons reload={questions.reload} />}>
            Add questions whose answers you know. Praman tries them all and shows what happened to each one. Add
            some that the documents can't answer, too: the right reply to those is a refusal.
          </Empty>
        ) : (
          <>
            <div className="relative">
              {!readOnly && (
                <div className="mb-4 flex justify-end sm:absolute sm:-top-1 sm:right-0 sm:mb-0">
                  <Button
                    kind="main"
                    busy={busy}
                    disabled={Boolean(jobs.running) || all.length === 0}
                    onClick={() => run(() => jobs.start("/runs"))}
                  >
                    Run test
                  </Button>
                </div>
              )}
              <Tabs names={VIEWS} chosen={view} choose={setView} label="Evals">
                <Alarm>{error}</Alarm>
                {view === "Results" ? (
                  <Ready from={runs}>{(found) => <Results {...found} questions={all.length} />}</Ready>
                ) : (
                  <Questions all={all} reload={questions.reload} />
                )}
              </Tabs>
            </div>
          </>
        )
      }
    </Ready>
  );
}

function Results({ runs, fresh, questions }: Runs & { questions: number }) {
  const [chosen, setChosen] = useState<number>();
  if (runs.length === 0) {
    return <Empty title="Not tested yet">{count(questions, "question")} ready. Run the test to see the score.</Empty>;
  }
  const at = Math.max(0, runs.findIndex((run) => run.id === (chosen ?? fresh)));
  return (
    <div className="space-y-10">
      <ScoreBar run={runs[at]} />
      {runs[at].id !== fresh && (
        <p className="text-sm">
          <span className="font-medium">This is not the score of what is in use now.</span>{" "}
          <span className="text-soft">It belongs to version {runs[at].version}, as it was on {when(runs[at].created)}.</span>
        </p>
      )}
      <RunTable runs={runs} fresh={fresh} chosen={runs[at].id} choose={setChosen} />
      <Attempts run={runs[at]} before={runs[at + 1]} />
    </div>
  );
}

function RunTable(props: { runs: Run[]; fresh: number | null; chosen: number; choose: (id: number) => void }) {
  return (
    <section>
      <h2 className="mb-3 text-base font-semibold">Test runs</h2>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[40rem] text-left text-sm tabular-nums">
          <thead className="text-[13px] text-soft">
            <tr className="border-b border-line">
              {["Version", "When", ...Object.values(OUTCOMES).map((one) => one.name), "Time"].map((name) => (
                <th key={name} scope="col" className="py-2 pr-4 font-normal">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {props.runs.map((run) => (
              <tr key={run.id} className={`border-b border-line ${run.id === props.chosen ? "bg-wash" : ""}`}>
                <td className="py-2.5 pr-4">
                  <button
                    type="button"
                    aria-pressed={run.id === props.chosen}
                    onClick={() => props.choose(run.id)}
                    className="font-mono font-medium underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
                  >
                    v{run.version}
                  </button>
                  {run.id === props.fresh && <span className="ml-2 text-[13px] text-soft">in use</span>}
                </td>
                <td className="pr-4 text-soft">{when(run.created)}</td>
                {(Object.keys(OUTCOMES) as Outcome[]).map((outcome) => (
                  <td key={outcome} className="pr-4">
                    {run.score[outcome]}
                  </td>
                ))}
                <td className="text-soft">{time(run.ms)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {new Set(props.runs.map((run) => run.version)).size > 4 && (
        <p className="mt-3 max-w-prose text-[13px] text-soft">
          You have tried several versions on the same questions. The best one may just be lucky on them, so add a
          few new questions before you trust it.
        </p>
      )}
    </section>
  );
}

const WORST_FIRST: Outcome[] = ["wrong", "not_answered", "right", "refused"];
const GOOD = (outcome: Outcome) => outcome === "right" || outcome === "refused";

function Attempts({ run, before }: { run: Run; before?: Run }) {
  const { secret } = useProject();
  const now = useData<Attempt[]>(secret, `/runs/${run.id}`);
  const old = useData<Attempt[]>(before && secret, `/runs/${before?.id}`);
  const was = new Map(old.data?.map((attempt) => [attempt.question_id, attempt.outcome]));
  return (
    <Ready from={now}>
      {(attempts) => {
        const both = attempts.filter((attempt) => was.has(attempt.question_id));
        const better = both.filter((a) => GOOD(a.outcome) && !GOOD(was.get(a.question_id)!)).length;
        const worse = both.filter((a) => !GOOD(a.outcome) && GOOD(was.get(a.question_id)!)).length;
        return (
          <section>
            <h2 className="text-base font-semibold">Every question</h2>
            {before && (
              <p className="mt-1 text-sm text-soft">
                Against the run before it (version {before.version}): {better} better, {worse} worse.
              </p>
            )}
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {[...attempts]
                .sort((a, b) => WORST_FIRST.indexOf(a.outcome) - WORST_FIRST.indexOf(b.outcome))
                .map((attempt) => (
                  <AttemptRow key={attempt.question_id} attempt={attempt} was={was.get(attempt.question_id)} />
                ))}
            </ul>
          </section>
        );
      }}
    </Ready>
  );
}

function AttemptRow({ attempt, was }: { attempt: Attempt; was?: Outcome }) {
  const { outcome, best } = attempt;
  const answered = outcome === "right" || outcome === "wrong";
  return (
    <li className="grid gap-x-6 gap-y-1.5 py-4 text-sm sm:grid-cols-[10rem_1fr]">
      <p className="flex items-center gap-2 self-start font-medium">
        <span className={`size-2.5 shrink-0 rounded-[3px] ${SHADES[outcome]}`} aria-hidden />
        {OUTCOMES[outcome].name}
      </p>
      <div className="min-w-0 space-y-1">
        <p dir="auto" className="font-medium">
          {attempt.question}
        </p>
        <p className="text-soft">
          {answered ? (
            <>
              Answered “<bdi>{best}</bdi>”
            </>
          ) : (
            "Stayed silent"
          )}
          {attempt.expected ? (
            outcome !== "right" && (
              <>
                . Expected “<bdi>{attempt.expected}</bdi>”
              </>
            )
          ) : (
            <>. The documents don't have the answer</>
          )}
          .
        </p>
        {was && was !== outcome && (
          <p className="flex items-center gap-1.5 text-[13px]">
            {OUTCOMES[was].name} <ArrowRight className="size-3.5" aria-label="then" /> {OUTCOMES[outcome].name}
          </p>
        )}
        {!attempt.counts && <p className="text-[13px] text-soft">Helped to choose settings, so it doesn't count.</p>}
      </div>
    </li>
  );
}

function Questions({ all, reload }: { all: Question[]; reload: () => Promise<void> }) {
  const { secret, readOnly } = useProject();
  const { error, run } = useAction();
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-soft">
          {count(all.length, "question")}, {all.filter((one) => one.answer === null).length} without an answer in the
          documents
        </p>
        {!readOnly && <AddButtons reload={reload} />}
      </div>
      <Alarm>{error}</Alarm>
      <ul className="divide-y divide-line border-y border-line">
        {all.map((one) => (
          <li key={one.id} className="flex items-start justify-between gap-4 py-3 text-sm">
            <div className="min-w-0">
              <p dir="auto" className="font-medium">
                {one.question}
              </p>
              <p className="text-soft">
                <bdi>{one.answer ?? "Should be refused"}</bdi>
                {one.written_by === "model" && <span className="text-[13px]"> · written by a language model</span>}
              </p>
            </div>
            {!readOnly && (
              <Button
                kind="bare"
                aria-label={`Delete: ${one.question}`}
                onClick={() =>
                  run(async () => {
                    await call(secret, `/questions/${one.id}`, { method: "DELETE" });
                    await reload();
                  })
                }
              >
                <Trash2 className="size-4" aria-hidden />
              </Button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function AddButtons({ reload }: { reload: () => Promise<void> }) {
  const [open, setOpen] = useState<"own" | "model">();
  const close = () => setOpen(undefined);
  return (
    <div className="flex flex-wrap gap-2">
      <Button onClick={() => setOpen("own")}>Add a question</Button>
      <Button onClick={() => setOpen("model")}>Let a model write some</Button>
      {open === "own" && <AddQuestion close={close} reload={reload} />}
      {open === "model" && (
        <Dialog title="Let a language model write questions" close={close}>
          <p className="mb-5 text-left text-sm text-soft">
            It reads up to 26 passages and writes one question for each. Praman keeps a question only when its answer
            really is in the passage. A few are written so that the documents can't answer them.
          </p>
          <div className="text-left">
            <ModelForm action="Write questions" path="/questions/write" done={close} />
          </div>
        </Dialog>
      )}
    </div>
  );
}

function AddQuestion({ close, reload }: { close: () => void; reload: () => Promise<void> }) {
  const { secret } = useProject();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [none, setNone] = useState(false);
  const [added, setAdded] = useState(0);
  const { busy, error, run } = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      await call(secret, "/questions", { body: { questions: [{ question, answer: none ? null : answer }] } });
      setQuestion("");
      setAnswer("");
      setAdded(added + 1);
      await reload();
    });
  };
  return (
    <Dialog title="Add a test question" close={close}>
      <form className="space-y-4 text-left" onSubmit={submit}>
        <Label text="Question">
          <input
            dir="auto"
            required
            maxLength={500}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            className={FIELD}
          />
        </Label>
        <Label text="Right answer" hint="Short, as it stands in the document. For example: 25 days">
          <input
            dir="auto"
            required={!none}
            disabled={none}
            maxLength={300}
            value={none ? "" : answer}
            onChange={(event) => setAnswer(event.target.value)}
            className={`${FIELD} disabled:bg-wash`}
          />
        </Label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4 accent-ink" checked={none} onChange={() => setNone(!none)} />
          The documents don't have the answer
        </label>
        <Alarm>{error}</Alarm>
        <div className="flex items-center justify-end gap-3">
          <span role="status" className="mr-auto text-sm text-soft">
            {added > 0 && `${count(added, "question")} added`}
          </span>
          <Button onClick={close}>Done</Button>
          <Button kind="main" type="submit" busy={busy}>
            Add
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
