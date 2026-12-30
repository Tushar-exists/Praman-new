import { ArrowRight, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { type Attempt, call, type Outcome, type Question, type Run, type Runs } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, Chip, Dialog, Empty, FIELD, Label, Panel, Ready, Tabs } from "../ui/basics";
import { Mark, SHADES } from "../ui/Cells";
import { RunScore } from "../ui/Score";
import { count, OUTCOMES, time, when } from "../ui/text";
import { useAfterJob } from "./jobs";
import { ModelForm } from "./ModelForm";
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
          <Panel>
            <Empty title="How would you know it works?" action={<AddButtons reload={questions.reload} />}>
              Add questions whose answers you know. Praman tries them all and shows what happened to each one. Add some
              that the documents can't answer, too: the right reply to those is a refusal.
            </Empty>
          </Panel>
        ) : (
          <div className="relative">
            {!readOnly && (
              <div className="mb-3 flex justify-end sm:absolute sm:right-0 sm:mb-0">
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
        )
      }
    </Ready>
  );
}

function Results({ runs, fresh, questions }: Runs & { questions: number }) {
  const { secret } = useProject();
  const [chosen, setChosen] = useState<number>();
  if (runs.length === 0) {
    return (
      <Panel>
        <Empty title="Not tested yet">{count(questions, "question")} ready. Run the test to see the score.</Empty>
      </Panel>
    );
  }
  const at = Math.max(
    0,
    runs.findIndex((run) => run.id === (chosen ?? fresh)),
  );
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-[1fr_22rem]">
        <Panel title={`Version ${runs[at].version}`} action={<Chip>{when(runs[at].created)}</Chip>}>
          <RunScore
            key={runs[at].id}
            secret={secret}
            run={runs[at]}
            choose={(id) => document.getElementById(`q${id}`)?.scrollIntoView({ block: "center" })}
          />
          {runs[at].id !== fresh && (
            <p className="mt-4 text-[13px] font-medium">This is not the score of what is in use now.</p>
          )}
        </Panel>
        <RunList runs={runs} fresh={fresh} chosen={runs[at].id} choose={setChosen} />
      </div>
      <Attempts run={runs[at]} before={runs[at + 1]} />
    </div>
  );
}

const OUTCOME_NAMES = Object.keys(OUTCOMES) as Outcome[];

function RunList(props: { runs: Run[]; fresh: number | null; chosen: number; choose: (id: number) => void }) {
  return (
    <Panel title="Test runs" flush>
      <ul className="max-h-[27rem] space-y-1 overflow-auto p-2">
        {props.runs.map((run) => (
          <li key={run.id}>
            <button
              type="button"
              aria-pressed={run.id === props.chosen}
              onClick={() => props.choose(run.id)}
              className="w-full rounded-lg px-3 py-3 text-left transition-colors hover:bg-ink/4 aria-pressed:bg-ink/5"
            >
              <span className="flex items-baseline justify-between text-[13px]">
                <span className="font-medium">
                  Version {run.version}
                  {run.id === props.fresh && <span className="font-normal text-soft"> in use</span>}
                </span>
                <span className="text-soft tabular-nums">{time(run.ms)}</span>
              </span>
              <span className="mt-2 flex h-2 gap-0.5" aria-hidden>
                {OUTCOME_NAMES.map(
                  (outcome) =>
                    run.score[outcome] > 0 && (
                      <span
                        key={outcome}
                        className={`rounded-[3px] ${SHADES[outcome]}`}
                        style={{ flexGrow: run.score[outcome], flexBasis: 0 }}
                      />
                    ),
                )}
              </span>
              <span className="mt-2 block text-xs text-soft">
                {run.score.right} right, {run.score.wrong} wrong, {run.score.refused} rightly refused,{" "}
                {run.score.not_answered} not answered
              </span>
            </button>
          </li>
        ))}
      </ul>
      {new Set(props.runs.map((run) => run.version)).size > 4 && (
        <p className="border-t border-ink/8 p-5 text-[13px] text-soft">
          You have tried several versions on the same questions. The best one may just be lucky on them, so add a few
          new questions before you trust it.
        </p>
      )}
    </Panel>
  );
}

const WORST_FIRST: Outcome[] = ["wrong", "not_answered", "right", "refused"];
const GOOD = (outcome: Outcome) => outcome === "right" || outcome === "refused";

function Attempts({ run, before }: { run: Run; before?: Run }) {
  const { secret } = useProject();
  const [only, setOnly] = useState("All");
  const now = useData<Attempt[]>(secret, `/runs/${run.id}`);
  const old = useData<Attempt[]>(before && secret, `/runs/${before?.id}`);
  const was = new Map(old.data?.map((attempt) => [attempt.question_id, attempt.outcome]));
  return (
    <Ready from={now}>
      {(attempts) => {
        const both = attempts.filter((attempt) => was.has(attempt.question_id));
        const better = both.filter((a) => GOOD(a.outcome) && !GOOD(was.get(a.question_id)!)).length;
        const worse = both.filter((a) => !GOOD(a.outcome) && GOOD(was.get(a.question_id)!)).length;
        const shown = attempts
          .filter((attempt) => only === "All" || OUTCOMES[attempt.outcome].name === only)
          .sort((a, b) => WORST_FIRST.indexOf(a.outcome) - WORST_FIRST.indexOf(b.outcome));
        return (
          <Panel
            title="Every question"
            flush
            action={
              before && (
                <span className="pr-2.5 text-[13px] text-soft">
                  Against version {before.version}: {better} better, {worse} worse
                </span>
              )
            }
          >
            <div className="flex flex-wrap gap-1 border-b border-ink/8 px-3 py-2">
              {["All", ...WORST_FIRST.map((outcome) => OUTCOMES[outcome].name)].map((name) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={name === only}
                  onClick={() => setOnly(name)}
                  className="h-7 rounded-md px-2.5 text-[13px] font-medium text-soft transition-colors hover:text-ink aria-pressed:bg-ink/6 aria-pressed:text-ink"
                >
                  {name}
                </button>
              ))}
            </div>
            <ul className="divide-y divide-ink/8">
              {shown.map((attempt) => (
                <AttemptRow key={attempt.question_id} attempt={attempt} was={was.get(attempt.question_id)} />
              ))}
            </ul>
          </Panel>
        );
      }}
    </Ready>
  );
}

function AttemptRow({ attempt, was }: { attempt: Attempt; was?: Outcome }) {
  const { outcome, best } = attempt;
  const answered = outcome === "right" || outcome === "wrong";
  return (
    <li id={`q${attempt.question_id}`} className="grid gap-x-6 gap-y-1.5 px-5 py-3.5 text-[13px] sm:grid-cols-[8.5rem_1fr]">
      <p className="flex h-5 items-center gap-2 font-medium">
        <Mark outcome={outcome} />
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
  const without = all.filter((one) => one.answer === null).length;
  return (
    <Panel
      flush
      title={`${count(all.length, "question")}, ${without} without an answer in the documents`}
      action={!readOnly && <AddButtons reload={reload} />}
    >
      <Alarm>{error}</Alarm>
      <ul className="divide-y divide-ink/8">
        {all.map((one) => (
          <li key={one.id} className="flex items-start justify-between gap-4 px-5 py-3 text-[13px]">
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
    </Panel>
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
            className={FIELD}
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
