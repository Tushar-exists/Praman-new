import { ArrowUp, Search } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { call, type Doc, type Question, type Reply } from "../api";
import { useAction, useData } from "../data";
import { to } from "../router";
import { Alarm, Button, Empty, look, Panel } from "../ui/basics";
import { Answer } from "../ui/Answer";
import { count } from "../ui/text";
import { AddQuestion } from "./AddQuestion";
import { useProject } from "./Shell";

export function Ask() {
  const { secret, readOnly } = useProject();
  const documents = useData<Doc[]>(secret, "/documents");
  const tests = useData<Question[]>(secret, "/questions");
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [reply, setReply] = useState<Reply>();
  const { busy, error, run } = useAction();
  const passages = documents.data?.reduce((sum, one) => sum + one.passages, 0) ?? 0;

  const ask = (text: string) =>
    run(async () => {
      setQuestion(text);
      setAsked(text);
      setReply(undefined);
      setReply(await call<Reply>(secret, "/ask", { body: { question: text } }));
    });

  if (documents.data?.length === 0) {
    return (
      <Panel>
        <Empty
          title="There is nothing to ask yet"
          action={
            <a {...to("/app/documents")} className={look("main")}>
              Add a document
            </a>
          }
        >
          Praman answers only from your documents.
        </Empty>
      </Panel>
    );
  }
  return (
    <div className="space-y-6">
      <form
        className="flex items-center gap-3 rounded-2xl border border-ink/12 bg-white py-2 pr-2 pl-4 shadow-sheet transition-colors focus-within:border-ink/40"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (question.trim()) ask(question.trim());
        }}
      >
        <Search className="size-[18px] shrink-0 text-soft" aria-hidden />
        <input
          dir="auto"
          autoFocus
          aria-label="Question"
          placeholder={passages ? `Ask ${count(passages, "passage")}, in any language` : "Ask in any language"}
          maxLength={500}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          className="h-10 min-w-0 flex-1 bg-transparent text-base outline-none placeholder:text-ink/40"
        />
        <Button kind="main" type="submit" busy={busy} disabled={!question.trim()} className="!h-10 !rounded-xl !px-4">
          {!busy && <ArrowUp className="size-4" aria-hidden />}
          Ask
        </Button>
      </form>
      <Alarm>{error}</Alarm>
      <p role="status" className="sr-only">
        {reply && (reply.answer ? `Answer: ${reply.answer}` : "I couldn't find this in the documents.")}
      </p>
      {busy && <Working passages={passages} />}
      {reply && (
        <Answer reply={reply}>{!readOnly && <Verdict key={asked} question={asked} answer={reply.answer} />}</Answer>
      )}
      {!reply && !busy && Boolean(tests.data?.length) && (
        <section>
          <h2 className="mb-3 px-1 text-[13px] font-normal !tracking-normal text-soft">Try one of the test questions</h2>
          <ul className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {spread(tests.data!, 6).map((one) => (
              <li key={one.id}>
                <button
                  type="button"
                  dir="auto"
                  onClick={() => ask(one.question)}
                  className="h-full min-h-20 w-full rounded-xl border border-ink/8 bg-white p-4 text-left text-[13px] leading-5 font-medium shadow-lift transition-[border-color,translate] hover:-translate-y-0.5 hover:border-ink/25"
                >
                  {one.question}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

/** Turns what the owner knows about an answer into a test question, which is how a project gets better. */
function Verdict({ question, answer }: { question: string; answer: string | null }) {
  const { secret } = useProject();
  const [open, setOpen] = useState(false);
  const [kept, setKept] = useState(false);
  const { busy, error, run } = useAction();
  const right = () =>
    run(async () => {
      await call(secret, "/questions", { body: { questions: [{ question, answer }] } });
      setKept(true);
    });
  return (
    <div className="mt-4 flex min-h-8 flex-wrap items-center gap-2 text-[13px]">
      {kept ? (
        <p role="status" className="text-soft">
          Kept as a test question.
        </p>
      ) : answer ? (
        <>
          <span className="mr-1 text-soft">Is this right?</span>
          <Button busy={busy} onClick={right}>
            Yes
          </Button>
          <Button onClick={() => setOpen(true)}>No</Button>
        </>
      ) : (
        <Button onClick={() => setOpen(true)}>Add as a test question</Button>
      )}
      <Alarm>{error}</Alarm>
      {open && <AddQuestion start={question} close={() => setOpen(false)} />}
    </div>
  );
}

const spread = <T,>(all: T[], n: number) =>
  all.length <= n ? all : Array.from({ length: n }, (_, i) => all[Math.floor((i * all.length) / n)]);

/** Counts the real seconds, so nobody wonders whether it hangs. */
function Working({ passages }: { passages: number }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((before) => before + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_17rem]">
      <div className="space-y-5">
        <p className="px-1 py-2 text-sm text-soft">
          Searching {count(passages, "passage")}, then reading the best ones.{" "}
          <span aria-hidden className="tabular-nums">
            {seconds} s
          </span>
          {seconds >= 10 && " Hard questions take longer."}
        </p>
        <div className="waiting space-y-3.5 rounded-xl border border-ink/8 bg-white px-10 py-9 shadow-sheet">
          {[92, 100, 96, 88, 40].map((width) => (
            <div key={width} className="h-2.5 rounded-full bg-ink/8" style={{ width: `${width}%` }} />
          ))}
        </div>
      </div>
    </div>
  );
}
