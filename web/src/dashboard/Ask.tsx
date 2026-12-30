import { type FormEvent, useState } from "react";
import { call, type Doc, type Question, type Reply } from "../api";
import { useAction, useData } from "../data";
import { to } from "../router";
import { Alarm, Button, Empty, FIELD, look } from "../ui/basics";
import { Answer } from "../ui/Answer";
import { useProject } from "./Shell";

export function Ask() {
  const { secret, readOnly } = useProject();
  const documents = useData<Doc[]>(secret, "/documents");
  const tests = useData<Question[]>(secret, "/questions");
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply>();
  const { busy, error, run } = useAction();

  const ask = (text: string) =>
    run(async () => {
      setQuestion(text);
      setReply(undefined);
      setReply(await call<Reply>(secret, "/ask", { body: { question: text } }));
    });

  if (documents.data?.length === 0) {
    return (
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
    );
  }
  return (
    <div className="max-w-3xl space-y-8">
      <form
        className="flex gap-2"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (question.trim()) ask(question.trim());
        }}
      >
        <input
          dir="auto"
          autoFocus
          aria-label="Question"
          placeholder="Ask in any language"
          maxLength={500}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          className={`${FIELD} !h-11 !text-base`}
        />
        <Button kind="main" type="submit" busy={busy} disabled={!question.trim()} className="!h-11 !px-5">
          Ask
        </Button>
      </form>
      {readOnly && !reply && !busy && (
        <section>
          <h2 className="mb-2 text-sm font-medium text-soft">Try one of its test questions</h2>
          <ul className="divide-y divide-line border-y border-line">
            {spread(tests.data ?? [], 6).map((one) => (
              <li key={one.id}>
                <button
                  type="button"
                  dir="auto"
                  onClick={() => ask(one.question)}
                  className="w-full py-3 text-left text-sm hover:underline"
                >
                  {one.question}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {busy && <Working />}
      <Alarm>{error}</Alarm>
      {reply && <Answer reply={reply} />}
    </div>
  );
}

const spread = <T,>(all: T[], n: number) =>
  all.length <= n ? all : Array.from({ length: n }, (_, i) => all[Math.floor((i * all.length) / n)]);

function Working() {
  return (
    <div role="status" className="space-y-3">
      <p className="waiting text-sm text-soft">
        Searching, then reading the best passages. This takes a few seconds, or longer for a hard question.
      </p>
    </div>
  );
}
