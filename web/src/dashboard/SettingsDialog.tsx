import { type ReactNode, useState } from "react";
import { call, type Graph, type Limit, type Suggestion, type Switches, type Version } from "../api";
import { useAction, useData } from "../data";
import { go } from "../router";
import { Alarm, Button, Dialog, Ready, Switch } from "../ui/basics";
import { inWords, time } from "../ui/text";
import { useAfterJob } from "./jobs";
import { useProject } from "./Shell";

const NAMES = [
  "words",
  "meaning",
  "graph",
  "graph_steps",
  "rerank",
  "compare",
  "second_look",
  "limit",
] as const satisfies (keyof Switches)[];
const only = (settings: Switches) =>
  Object.fromEntries(NAMES.map((name) => [name, settings[name]])) as Switches;
const same = (a: Switches, b: Switches) => NAMES.every((name) => a[name] === b[name]);

export function SettingsDialog({ close }: { close: () => void }) {
  const { secret } = useProject();
  const versions = useData<Version[]>(secret, "/versions");
  return (
    <Dialog title="Settings" size="wide" close={close}>
      <Ready from={versions}>
        {(all) => <Form active={only(all.find((version) => version.active)!.settings)} close={close} />}
      </Ready>
    </Dialog>
  );
}

function Form({ active, close }: { active: Switches; close: () => void }) {
  const { secret, readOnly, renew } = useProject();
  const [now, setNow] = useState(active);
  const set = (change: Partial<Switches>) => setNow({ ...now, limit: null, ...change });
  const graph = useData<Graph>(secret, "/graph");
  const limits = useData<Limit[]>(secret, "/limits");
  const { busy, error, run } = useAction();

  const searches = [now.words, now.meaning, now.graph].filter(Boolean).length;
  const last = (on: boolean) => (on && searches === 1 ? "At least one search must stay on." : undefined);
  const untested = same({ ...now, limit: null }, { ...active, limit: null })
    ? undefined
    : "Save these switches and run a test first. The limit builds on that test.";

  const save = () =>
    run(async () => {
      await call(secret, "/settings", { body: now });
      renew();
    });

  return (
    <div>
      {!readOnly && <Suggest use={(switches) => setNow({ ...only(switches), limit: null })} />}
      <ul className="divide-y divide-line border-y border-line">
        <Row
          name="Word search"
          about="Finds passages that share words with the question. Best for names, codes and numbers."
          on={now.words}
          set={(words) => set({ words })}
          blocked={last(now.words)}
        />
        <Row
          name="Meaning search"
          about="Finds passages that say something similar, in other words or in another language."
          on={now.meaning}
          set={(meaning) => set({ meaning })}
          blocked={last(now.meaning)}
        />
        <Row
          name="Knowledge graph"
          about="Starts from the things a question names, and follows their links to other passages."
          on={now.graph}
          set={(on) => set({ graph: on })}
          blocked={last(now.graph) ?? (graph.data?.links ? undefined : "Build the graph first, on the Graph page.")}
        >
          <Choice
            label="Follow"
            value={now.graph_steps}
            set={(steps) => set({ graph_steps: steps })}
            options={[
              [1, "1 step"],
              [2, "2 steps"],
            ]}
          />
        </Row>
        <Row
          name="Reranking"
          about="A second model reads the question with each passage, and puts the best ones first."
          on={now.rerank}
          set={(rerank) => set({ rerank, second_look: rerank && now.second_look })}
        >
          <Choice
            label="Compare"
            value={now.compare}
            set={(compare) => set({ compare })}
            options={[10, 20, 30, 40, 50].map((n) => [n, `${n} passages`])}
          />
        </Row>
        <Row
          name="Second look"
          about="If even the best passage looks weak, compares 100 before giving up. Slower for hard questions."
          on={now.second_look}
          set={(second_look) => set({ second_look })}
          blocked={now.rerank ? undefined : "Needs reranking."}
        />
        <li className="py-4">
          <fieldset>
            <legend className="text-sm font-medium">Limit on wrong answers</legend>
            <p className="mt-0.5 text-[13px] text-soft">
              Stays silent more often, so that at most this share of its answers is wrong. Praman accepts a limit
              only when your test proves it with 95% certainty.
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-4">
              <LimitButton chosen={now.limit === null} choose={() => setNow({ ...now, limit: null })} name="Off" />
              {(limits.data ?? []).map((one) => {
                const problem = readOnly ? "The sample can't be changed." : (untested ?? one.problem);
                return (
                  <LimitButton
                    key={one.limit}
                    name={`${one.limit}%`}
                    chosen={now.limit === one.limit}
                    choose={() => setNow({ ...now, limit: one.limit })}
                    problem={problem}
                  />
                );
              })}
            </div>
            <LimitNote limits={limits.data} chosen={now.limit} untested={untested} />
          </fieldset>
        </li>
      </ul>
      <Alarm>{limits.error ?? error}</Alarm>
      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={close}>{readOnly ? "Close" : "Cancel"}</Button>
        {!readOnly && (
          <Button kind="main" busy={busy} disabled={same(now, active)} onClick={save}>
            Save as a new version
          </Button>
        )}
      </div>
    </div>
  );
}

function Row(props: {
  name: string;
  about: string;
  on: boolean;
  set: (on: boolean) => void;
  blocked?: string;
  children?: ReactNode;
}) {
  return (
    <li className="flex items-start justify-between gap-6 py-4">
      <div className="min-w-0">
        <p className="text-sm font-medium">{props.name}</p>
        <p className="mt-0.5 text-[13px] text-soft">{props.about}</p>
        {props.blocked && <p className="mt-1 text-[13px] font-medium">{props.blocked}</p>}
        {props.on && props.children && <div className="mt-2.5">{props.children}</div>}
      </div>
      <Switch label={props.name} on={props.on} set={props.set} disabled={Boolean(props.blocked)} />
    </li>
  );
}

function Choice<T extends number>(props: {
  label: string;
  value: T;
  set: (value: T) => void;
  options: [T, string][];
}) {
  return (
    <label className="flex items-center gap-2 text-[13px]">
      {props.label}
      <select
        value={props.value}
        onChange={(event) => props.set(Number(event.target.value) as T)}
        className="h-8 rounded-md border border-line bg-white px-2"
      >
        {props.options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

function LimitButton(props: { name: string; chosen: boolean; choose: () => void; problem?: string | null }) {
  return (
    <button
      type="button"
      aria-pressed={props.chosen}
      disabled={Boolean(props.problem) && !props.chosen}
      onClick={props.choose}
      className="h-9 rounded-lg border border-line text-sm font-medium transition-colors hover:border-ink/40 disabled:text-ink/35 disabled:hover:border-line aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white"
    >
      {props.name}
    </button>
  );
}

function LimitNote(props: { limits?: Limit[]; chosen: Switches["limit"]; untested?: string }) {
  const chosen = props.limits?.find((one) => one.limit === props.chosen);
  if (chosen?.at_most !== undefined && !chosen.problem) {
    return (
      <p className="mt-3 text-[13px]">
        In the check, {chosen.wrong} of {chosen.answers} answers were wrong. So the true share is at most{" "}
        {chosen.at_most}%.
      </p>
    );
  }
  const reasons = props.untested ? [props.untested] : (props.limits ?? []).flatMap((one) => one.problem ?? []);
  return [...new Set(reasons)].map((reason) => (
    <p key={reason} className="mt-2 text-[13px] text-soft">
      {reason}
    </p>
  ));
}

/** Tries ready-made settings on half of the test questions, and fills in the best one. */
function Suggest({ use }: { use: (switches: Switches) => void }) {
  const { secret, jobs } = useProject();
  const suggestion = useData<Suggestion | null>(secret, "/suggestion");
  const { busy, error, run } = useAction();
  useAfterJob(suggestion.reload);
  const results = suggestion.data?.results;
  const comparing = jobs.running?.kind === "suggestion";
  return (
    <section className="mb-6 rounded-xl bg-wash p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-sm text-[13px] text-soft">
          {comparing
            ? `Trying every combination on your questions: ${jobs.running!.done} of ${jobs.running!.total}.`
            : "Not sure? Praman can try ready-made settings on your own test questions."}
        </p>
        <Button
          busy={busy || comparing}
          disabled={Boolean(jobs.running)}
          onClick={() => run(() => jobs.start("/suggestion"))}
        >
          Suggest settings
        </Button>
      </div>
      <Alarm>{error}</Alarm>
      {results && !comparing && (
        <ol className="mt-3 divide-y divide-line border-t border-line text-[13px]">
          {results.map((one, i) => (
            <li key={one.name} className="flex items-center justify-between gap-3 py-2">
              <span title={inWords(one.switches)}>
                <span className={i === 0 ? "font-medium" : ""}>{one.name}</span>
                <span className="text-soft">
                  : {one.score.right + one.score.refused} right, {one.score.wrong} wrong, {time(one.ms)}
                </span>
              </span>
              <Button kind={i === 0 ? "line" : "bare"} className="!h-7" onClick={() => use(one.switches)}>
                Fill in
              </Button>
            </li>
          ))}
        </ol>
      )}
      {error?.includes("test question") && (
        <Button kind="bare" onClick={() => go("/app/evals")}>
          Go to Evals
        </Button>
      )}
    </section>
  );
}
