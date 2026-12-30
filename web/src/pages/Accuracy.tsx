import { ArrowLeft, ArrowRight, FileUp, ListChecks, Play, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, type Allowed, type Item, type Outcome, type Report, type Setting } from "../api";
import type { View } from "../App";
import { Badge, OUTCOMES, Receipt } from "../Receipt";
import { Button, Choice, Empty, look, Section } from "../ui";

const NEEDED = 6;
const ORDER: Outcome[] = ["right", "refused", "missed", "wrong"];
const percent = (x: number) => `${Math.round(x * 100)}%`;

export default function Accuracy(view: View) {
  const { project, apiKey, busy, run, refresh } = view;
  const { report, tests, documents, read_only } = project;
  const enough = tests.filter((t) => t.answer).length >= NEEDED;
  const score = () => run("Testing five ways to search", async () => { await api(apiKey).score(); await refresh(); });
  if (!documents.length) return <Empty icon={FileUp} title="Add a document first"><a className={`${look("main")} mt-3 text-white`} href="#documents">Add documents</a></Empty>;
  return (
    <>
      {report ? <Results key={report.made} report={report} view={view} />
        : <Empty icon={ListChecks} title={enough ? "Your test is ready" : `Add at least ${NEEDED} test questions`}>{enough ? "Find out how often the answers are right" : "Praman uses them to check its own answers"}</Empty>}
      <Section title="Test questions" action={!read_only && <Button look="main" icon={Play} disabled={busy || !enough} onClick={score}>Run the test</Button>}>
        {!read_only && <AddTest {...view} />}
        <div className="max-h-[480px] overflow-y-auto"><table className="table"><tbody>{tests.map((t) => (
          <tr key={t.id}><td>{t.question}</td><td className="text-soft">{t.answer ?? "Should refuse"}</td>{!read_only && <td className="w-9"><Button look="quiet" icon={Trash2} aria-label="Delete this test" disabled={busy} onClick={() => run("Deleting", async () => { await api(apiKey).removeTest(t.id); await refresh(); })} /></td>}</tr>
        ))}</tbody></table></div>
      </Section>
    </>
  );
}

function Results({ report, view: { project, apiKey, run, refresh } }: { report: Report; view: View }) {
  const [allowed, setAllowed] = useState<Allowed>(report.allowed);
  const dial = report.dial.find((d) => d.allowed === allowed)!;
  const shown = report.items.map((item, at) => ({ item, outcome: dial.outcomes[at] })).filter(({ item }) => item.held_out);
  const [at, setAt] = useState(() => opening(shown));
  const { item, outcome } = shown[at];
  const total = shown.length;
  const turn = (value: Allowed) => {
    setAllowed(value);
    if (!project.read_only) run("Saving", async () => { await api(apiKey).turn(value); await refresh(); });
  };
  const best = report.methods.find((m) => m.method === report.method)!;
  return (
    <>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div><h2 className="text-[28px] leading-9 font-semibold tracking-[-0.01em]">{dial.score.right + dial.score.refused} of {total} handled correctly</h2><p className="text-soft">Praman answers from your documents and shows the proof. Here it tests itself on {project.name}.</p></div>
        <ul className="flex flex-wrap gap-x-5 gap-y-1">{ORDER.map((o) => <li key={o} className="flex items-center gap-2"><Square outcome={o} />{OUTCOMES[o].label}<b className="font-semibold">{dial.score[o]}</b></li>)}</ul>
      </div>

      <div onKeyDown={(e) => { const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (step) setAt((at + step + total) % total); }}>
        <Shown key={at + outcome} item={item} outcome={outcome} />
        <div className="mt-3 flex items-center gap-2">
          <Button look="quiet" icon={ArrowLeft} aria-label="Previous question" onClick={() => setAt((at - 1 + total) % total)} />
          <ol className="flex flex-1 overflow-x-auto py-1">{shown.map((s, n) => (
            <li key={n} className="flex-1"><button aria-label={`Question ${n + 1}: ${s.item.question}. ${OUTCOMES[s.outcome].label}`} title={s.item.question} aria-current={n === at} onClick={() => setAt(n)} className="group grid h-9 w-full min-w-8 place-items-center"><Square outcome={s.outcome} chosen={n === at} /></button></li>
          ))}</ol>
          <Button look="quiet" icon={ArrowRight} aria-label="Next question" onClick={() => setAt((at + 1) % total)} />
        </div>
      </div>

      <div className="mt-10 grid gap-x-12 gap-y-10 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 text-base font-semibold">Wrong answers you'll accept</h2>
          <Choice label="Wrong answers you'll accept" options={report.dial.map((d) => [String(d.allowed), d.allowed === null ? "Balanced" : `Up to ${percent(d.allowed)}`] as const)} value={String(allowed)} onChange={(value) => turn(value === "null" ? null : (Number(value) as Allowed))} />
          <Doubt dial={dial} />
        </section>
        <section>
          <h2 className="mb-3 text-base font-semibold">Best way to search these documents</h2>
          <ul>{report.methods.map((m) => (
            <li key={m.method} className={`grid h-10 grid-cols-[minmax(0,1fr)_96px_40px] items-center gap-3 border-t border-line ${m.method === best.method ? "font-semibold" : "text-soft"}`}><span className="truncate">{m.label}</span><span className="h-1.5 overflow-hidden rounded-full bg-line"><i className={`block h-full rounded-full ${m.method === best.method ? "bg-ink" : "bg-[#a9aca8]"}`} style={{ width: percent(m.right) }} /></span><span className="text-right">{percent(m.right)}</span></li>
          ))}</ul>
        </section>
      </div>
      <p className="mt-4 mb-10 text-[13px] text-soft">The method and the limit were chosen with half of the questions. Everything here is measured on the other {total}.</p>
    </>
  );
}

/** Opens on the right answer that says the most. */
function opening(shown: { item: Item; outcome: Outcome }[]) {
  const size = shown.map(({ item, outcome }) => (outcome === "right" ? item.answer!.length : 0));
  return size.indexOf(Math.max(...size));
}

/** Says how far a small test can be trusted, instead of turning it into a promise. */
function Doubt({ dial }: { dial: Setting }) {
  const { right, wrong } = dial.score;
  const answers = right + wrong;
  if (!answers) return <p className="mt-4">It would answer nothing at this limit.</p>;
  return (
    <div className="mt-5" aria-live="polite">
      <div className="relative h-2 rounded-full bg-line"><i className="absolute inset-y-0 left-0 rounded-full bg-bad/25 transition-[width] duration-200" style={{ width: percent(dial.at_most) }} /><i className="absolute inset-y-0 left-0 rounded-full bg-bad transition-[width] duration-200" style={{ width: percent(wrong / answers) }} />
        {dial.allowed !== null && <i className="absolute -inset-y-1.5 w-0.5 bg-ink" style={{ left: percent(dial.allowed) }} />}</div>
      <p className="mt-3"><b className="font-semibold">{wrong} of {answers} answers were wrong.</b> With a test this small, the true share could be up to {percent(dial.at_most)}.</p>
      {dial.allowed !== null && <p className="mt-1 text-soft">{dial.proved ? `Good enough to rely on ${percent(dial.allowed)}.` : answers < dial.needed! ? `To be sure of ${percent(dial.allowed)}, it needs at least ${dial.needed} answers in the test.` : `Not proven to stay under ${percent(dial.allowed)}.`}</p>}
    </div>
  );
}

const Square = ({ outcome, chosen = false }: { outcome: Outcome; chosen?: boolean }) => {
  const { icon: Icon, box } = OUTCOMES[outcome];
  return <i className={`grid size-5 place-items-center rounded transition-shadow duration-100 ${box} ${chosen ? "ring-2 ring-ink ring-offset-2" : ""}`}><Icon size={13} strokeWidth={2.6} /></i>;
};

function Shown({ item, outcome }: { item: Item; outcome: Outcome }) {
  const answered = outcome === "right" || outcome === "wrong";
  return (
    <Receipt question={item.question} badge={<Badge outcome={outcome} />} source={item.source} text={item.text} quote={answered ? item.quote : null}
      answer={answered ? item.answer : <span className="text-soft">{outcome === "refused" ? "Not in these documents" : "Not sure enough to say"}</span>}
      aside={outcome === "wrong" || outcome === "missed" ? <>Should be: <span className="font-medium text-ink">{item.expected ?? "no answer"}</span></> : undefined} />
  );
}

function AddTest({ project, apiKey, busy, run, refresh }: View) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const add = (event: FormEvent) => {
    event.preventDefault();
    run("Adding", async () => { await api(apiKey).addTest(question, answer); setQuestion(""); setAnswer(""); await refresh(); });
  };
  return (
    <form className="mb-3 flex flex-wrap gap-2" onSubmit={add}>
      <input className="field min-w-0 flex-[2] basis-64" required minLength={3} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Question" aria-label="Question" />
      <input className="field min-w-0 flex-1 basis-48" value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Answer, or empty if it should refuse" aria-label="Expected answer" />
      <Button type="submit" icon={Plus} disabled={busy}>Add</Button>
      {project.can_write && <Button icon={Sparkles} disabled={busy} onClick={() => run("Writing questions from your documents", async () => { await api(apiKey).writeTests(); await refresh(); })}>Write them for me</Button>}
    </form>
  );
}
