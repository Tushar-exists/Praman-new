import { RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Recording, Sample } from "../api";
import { Button, Switch } from "../ui/basics";
import { SampleLink } from "./SampleLink";
import type { Catalogue, Moment } from "./scene";

const SAY: Record<Moment, (run: Recording, count: number) => string> = {
  search: (_, count) => `Searching ${count} passages by words and by meaning. The best stand highest.`,
  compare: (run) => `A second model compares ${run.compared.length} of them with the question.`,
  read: (run) => `A reading model looks for the answer in the best ${run.read.length}.`,
  end: () => "",
};

/** The picture at the top: a recorded real run, played with the cards of the sample. */
export function Demo({ sample }: { sample: Sample }) {
  const box = useRef<HTMLDivElement>(null);
  const catalogue = useRef<Catalogue>(null);
  const [reranked, setReranked] = useState(true);
  const [question, setQuestion] = useState(sample.recordings[0].question);
  const [moment, setMoment] = useState<Moment>();
  const [round, setRound] = useState(0);
  const [ready, setReady] = useState<boolean>();
  const count = sample.lengths.length;
  const questions = [...new Set(sample.recordings.map((run) => run.question))];
  const run = sample.recordings.find((one) => one.question === question && one.reranked === reranked)!;

  useEffect(() => {
    let gone = false;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    Promise.all([import("./scene"), document.fonts.load("40px 'Geist Variable'")])
      .then(([{ Catalogue }]) => {
        if (gone) return;
        catalogue.current = new Catalogue(box.current!, count, still, setMoment);
        setReady(true);
      })
      // Without WebGL, the text below the picture says it all.
      .catch(() => {
        if (gone) return;
        setReady(false);
        setMoment("end");
      });
    return () => {
      gone = true;
      catalogue.current?.dispose();
      catalogue.current = null;
    };
  }, [count]);

  useEffect(() => {
    if (!ready) return;
    setMoment(undefined);
    catalogue.current?.play(run);
  }, [ready, run, round]);

  return (
    <section aria-label="A real run, recorded">
      <p dir="auto" className="mx-auto mt-8 max-w-2xl text-center text-xl font-medium text-balance">
        {question}
      </p>
      {ready !== false && <div ref={box} className="h-[20rem] w-full sm:h-[min(32rem,56vh)]" />}
      <div className="mx-auto grid max-w-6xl gap-x-16 gap-y-8 border-t border-line pt-6 lg:grid-cols-[1fr_26rem]">
        <div aria-live="polite" className="min-h-28">
          {moment === "end" ? (
            <Outcome run={run} count={count} />
          ) : (
            <p className="text-[15px] text-soft">{moment && SAY[moment](run, count)}</p>
          )}
        </div>
        <div className="space-y-4">
          <div role="radiogroup" aria-label="Question" className="flex flex-col gap-2">
            {questions.map((one) => (
              <button
                key={one}
                type="button"
                role="radio"
                aria-checked={one === question}
                onClick={() => setQuestion(one)}
                className="group flex items-baseline gap-3 rounded text-left text-sm text-soft transition-colors hover:text-ink aria-checked:text-ink"
              >
                <span
                  aria-hidden
                  className="size-2 shrink-0 rounded-full border border-ink/40 group-aria-checked:border-ink group-aria-checked:bg-ink"
                />
                <bdi>{one}</bdi>
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between border-t border-line pt-4">
            <span className="flex items-center gap-2.5 text-sm font-medium">
              <Switch label="Reranking" on={reranked} set={setReranked} />
              Reranking
            </span>
            <Button onClick={() => setRound(round + 1)}>
              <RotateCcw className="size-4" aria-hidden />
              Replay
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}

function Outcome({ run, count }: { run: Recording; count: number }) {
  const { proof, compared } = run;
  const compare = compared.length === count ? `all ${count}` : `${compared.length} of the ${count}`;
  const looked = compared.length ? `It compared ${compare} passages` : "It ran without reranking";
  return (
    <div className="enter">
      <p className="text-3xl font-semibold tracking-tight">{proof ? proof.answer : "Refused"}</p>
      <p className="mt-2 max-w-xl text-[15px] text-soft">
        {proof
          ? "The exact words of the document, marked where they stand."
          : "No passage held a good enough answer, so Praman said so and didn't guess."}
      </p>
      <p className="mt-3 text-[13px] text-soft">
        A real run, recorded on a laptop. {looked} and took {run.seconds} s. We chose these three questions to show
        what can happen. Many others get no answer.{" "}
        <SampleLink path="/app/ask">Ask it yourself</SampleLink>
      </p>
    </div>
  );
}
