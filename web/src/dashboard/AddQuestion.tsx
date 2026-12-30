import { type FormEvent, useState } from "react";
import { call } from "../api";
import { useAction } from "../data";
import { Alarm, Button, Dialog, FIELD, Label } from "../ui/basics";
import { count } from "../ui/text";
import { useProject } from "./Shell";

/** The form stays open after "Add", because questions come in groups. */
export function AddQuestion({ start = "", close }: { start?: string; close: () => void }) {
  const { secret } = useProject();
  const [question, setQuestion] = useState(start);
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
