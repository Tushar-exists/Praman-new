import { FileText, TextQuote } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Checked, type CheckedDraft } from "../api";
import { useAction } from "../data";
import { Alarm, Button } from "./basics";
import { count } from "./text";

/** About the sample document. One number is wrong, and one famous line can't be in a text from before
 * the flight. */
export const SAMPLE_DRAFT = `The crew would be "outside the lunar module" for a while: "up to 2 hours and 40 minutes". The kit says that "the first astronaut on the Moon's surface will be ... Neil A. Armstrong", and it gives an "escape velocity 1.84 miles per second". He would then say "one small step for man, one giant leap for mankind". It was a great summer.`;

/** Never "verified" or "correct": a quote can stand there word for word, and still be unfair. */
const STATUS: Record<Checked["status"], { name: string; about?: string }> = {
  exact: { name: "Word for word" },
  shortened: { name: "Words left out", about: "Check that these words don't change the meaning." },
  changed: { name: "Wording differs" },
  not_found: { name: "Not found in these files", about: "Neither these words nor anything close to them." },
  held_back: {
    name: "Held back",
    about: "This text may hold an order for the AI. Read it on the Documents page first.",
  },
};
const ORDER: Checked["status"][] = ["not_found", "changed", "held_back", "shortened", "exact"];
const isThere = ({ status }: Checked) => status === "exact" || status === "shortened";

export function CheckDraft({ secret, start = "", auto }: { secret: string; start?: string; auto?: boolean }) {
  const [draft, setDraft] = useState(start);
  const [found, setFound] = useState<CheckedDraft>();
  const { busy, error, run } = useAction();
  const running = useRef(false);

  const check = () => run(async () => setFound(await call<CheckedDraft>(secret, "/check", { body: { draft } })));
  const first = useCallback(check, []);
  useEffect(() => {
    if (!auto || running.current) return;
    running.current = true;
    first();
  }, [auto, first]);

  return (
    <div className="space-y-5">
      <form
        className="rounded-2xl border border-ink/12 bg-white shadow-sheet transition-colors focus-within:border-ink/40"
        onSubmit={(event) => {
          event.preventDefault();
          check();
        }}
      >
        <textarea
          dir="auto"
          aria-label="Draft"
          placeholder={'Paste a text with "quotes" from your documents'}
          maxLength={50_000}
          rows={6}
          value={draft}
          onChange={(event) => {
            setDraft(event.target.value);
            setFound(undefined);
          }}
          className="block w-full resize-y rounded-t-2xl bg-transparent px-5 pt-4 pb-2 text-[15px] leading-7 outline-none placeholder:text-soft"
        />
        <div className="flex flex-wrap items-center justify-between gap-3 py-2.5 pr-2.5 pl-5">
          <p className="text-[13px] text-soft">Your draft is checked and not saved.</p>
          <Button kind="main" type="submit" busy={busy} disabled={!draft.trim()}>
            Check the quotes
          </Button>
        </div>
      </form>
      <Alarm>{error}</Alarm>
      {found && <Result found={found} />}
    </div>
  );
}

function Result({ found }: { found: CheckedDraft }) {
  const quotes = found.pieces.flatMap(({ checked }) => (checked ? [checked] : []));
  const look = quotes.filter((one) => one.status !== "exact").length;
  const rest = found.sentences_without_quote;
  return (
    <section aria-label="Result" className="enter space-y-5">
      <header role="status" className="px-1">
        <p className="text-2xl leading-tight font-semibold tracking-[-0.03em]">
          {quotes.length === 0
            ? "There are no quotes in this text"
            : look
              ? `${look} of ${count(quotes.length, "quote")} ${look === 1 ? "needs" : "need"} a look`
              : `${quotes.length === 1 ? "The quote stands" : `All ${quotes.length} quotes stand`} in your documents`}
        </p>
        <p className="mt-1.5 text-sm text-soft">
          {quotes.length === 0 && "Put what you quote between quotation marks. "}
          {rest > 0 && `${count(rest, "sentence")} without a quote ${rest === 1 ? "was" : "were"} not checked.`}
        </p>
      </header>
      {quotes.length > 0 && (
        <>
          <p
            dir="auto"
            className="rounded-xl border border-ink/8 bg-white px-6 py-6 text-[15px] leading-8 break-words whitespace-pre-wrap text-ink/70 shadow-sheet"
          >
            {found.pieces.map(({ text, checked }, i) =>
              !checked ? (
                <span key={i}>{text}</span>
              ) : isThere(checked) ? (
                <mark key={i} className="text-ink">
                  {text}
                </mark>
              ) : (
                <span
                  key={i}
                  className="text-ink underline decoration-alarm decoration-wavy decoration-1 underline-offset-4"
                >
                  {text}
                </span>
              ),
            )}
          </p>
          <ul className="divide-y divide-ink/8 rounded-xl border border-ink/8 bg-white shadow-lift">
            {[...quotes]
              .sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status))
              .map((one, i) => (
                <Quote key={i} {...one} />
              ))}
          </ul>
        </>
      )}
    </section>
  );
}

function Quote(one: Checked) {
  const { name, about } = STATUS[one.status];
  return (
    <li className="grid gap-x-6 gap-y-2 px-5 py-4 text-sm sm:grid-cols-[11rem_1fr]">
      <p className={`font-medium ${one.status === "exact" || one.status === "shortened" ? "" : "text-alarm"}`}>{name}</p>
      <div className="min-w-0 space-y-2.5">
        <p dir="auto" className="flex gap-2 break-words">
          <TextQuote className="mt-0.5 size-4 shrink-0 text-ink/40" aria-hidden />
          {one.quote}
        </p>
        {one.differences.length > 0 && (
          <ul className="space-y-1">
            {one.differences.map((difference, i) => (
              <li key={i} dir="auto" className="break-words">
                {!difference.document ? (
                  <>
                    <b className="font-semibold">{difference.quote}</b> is not in the document
                  </>
                ) : !difference.quote ? (
                  <>
                    The document also says <b className="font-semibold">{difference.document}</b>
                  </>
                ) : (
                  <>
                    You wrote <b className="font-semibold">{difference.quote}</b>, the document says{" "}
                    <b className="font-semibold">{difference.document}</b>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
        {one.left_out.map((words, i) => (
          <p key={i} dir="auto" className="break-words">
            Left out: <b className="font-semibold">{words}</b>
          </p>
        ))}
        {about && <p className="text-soft">{about}</p>}
        {one.places.map((place) => (
          <div key={place.document} className="border-l-2 border-ink/10 pl-3 text-[13px] leading-6 text-soft">
            <p className="flex items-center gap-1.5 font-medium text-ink">
              <FileText className="size-3.5 text-soft" aria-hidden />
              {place.document}
              {place.times > 1 && <span className="font-normal text-soft">{place.times} times</span>}
            </p>
            <p dir="auto" className="break-words">
              {place.before}
              {isThere(one) ? <mark className="text-ink">{place.text}</mark> : <span className="text-ink">{place.text}</span>}
              {place.after}
            </p>
          </div>
        ))}
      </div>
    </li>
  );
}
