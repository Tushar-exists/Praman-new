import { ArrowRight, FileUp } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, SAMPLE_KEY, type Reply } from "../api";
import type { View } from "../App";
import { Receipt } from "../Receipt";
import { Button, Choice, Empty, look, Section } from "../ui";

export default function Ask({ project, apiKey, ready, busy, run }: View) {
  const [text, setText] = useState("");
  const [style, setStyle] = useState<Reply["style"]>("quote");
  const examples = apiKey === SAMPLE_KEY ? ready?.replies ?? {} : {};
  const [asked, setAsked] = useState<{ question: string; reply: Reply } | null>(null);
  if (!project.documents.length) return <Empty icon={FileUp} title="Add a document first"><a className={`${look("main")} mt-3 text-white`} href="#documents">Add documents</a></Empty>;

  const ask = (question: string) => {
    setText(question);
    if (style === "quote" && examples[question]) return setAsked({ question, reply: examples[question] });
    run("Looking for proof", async () => { const reply = await api(apiKey).ask(question, style); setAsked({ question, reply }); });
  };
  const submit = (event: FormEvent) => { event.preventDefault(); if (text.trim().length > 2) ask(text.trim()); };
  const suggested = Object.keys(examples).length ? Object.keys(examples) : project.tests.slice(0, 3).map((t) => t.question);
  const reply = asked?.reply;
  const source = reply?.sources[(reply.quoted_from ?? 1) - 1];
  return (
    <>
      <form onSubmit={submit} className="flex h-14 items-center gap-2 rounded-lg border border-line pr-2 pl-5 focus-within:border-ink">
        <input autoFocus className="min-w-0 flex-1 text-lg outline-none" value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="Ask your documents" aria-label="Question" />
        <Button type="submit" look="main" icon={ArrowRight} aria-label="Ask" disabled={busy || text.trim().length < 3} />
      </form>
      <div className="mt-3 mb-8 flex flex-wrap items-center gap-2">
        {project.can_write && <Choice label="Kind of answer" options={[["quote", "Exact quote"], ["written", "Written answer"]] as const} value={style} onChange={setStyle} />}
        {suggested.map((question) => <Button key={question} disabled={busy} className="max-w-full min-w-0" onClick={() => ask(question)}><span className="truncate">{question}</span></Button>)}
      </div>
      {asked && reply && (
        <div key={reply.id + asked.question}>
          <Receipt question={asked.question} answer={reply.answer ?? <span className="text-soft">Not in these documents</span>} source={source?.document ?? null} text={source?.text ?? ""} quote={reply.quote}
            badge={<span className="shrink-0 text-soft">{(reply.ms / 1000).toFixed(1)} s</span>} aside={reply.answer ? undefined : "This was the closest passage."} />
          <Section title="How it found this" note={reply.searched_wider ? "The first results looked weak, so it searched wider." : undefined}>
            <div className="overflow-x-auto"><table className="table min-w-[560px]">
              <thead><tr><th>Passage</th><th className="w-28 text-right!">By words</th><th className="w-28 text-right!">By meaning</th><th className="w-28 text-right!">Final</th></tr></thead>
              <tbody>{reply.sources.map((s) => (
                <tr key={s.number} className={s === source ? "" : "text-soft"}><td className="max-w-0"><span className="block truncate">{s.text}</span></td><Rank place={s.ranks.words} /><Rank place={s.ranks.meaning} /><Rank place={s.ranks.final} /></tr>
              ))}</tbody>
            </table></div>
          </Section>
        </div>
      )}
    </>
  );
}

const Rank = ({ place }: { place?: number }) => <td className="text-right">{place ? <span className={place === 1 ? "font-semibold text-ink" : ""}>{place}</span> : "–"}</td>;
