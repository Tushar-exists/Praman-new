import { ArrowRight, ArrowUpRight } from "lucide-react";
import type { ReactNode } from "react";
import type { Runs, Sample } from "../api";
import { useData } from "../data";
import { choose, SAMPLE } from "../keys";
import { go, to } from "../router";
import { Code, look, Ready } from "../ui/basics";
import { CheckDraft, SAMPLE_DRAFT } from "../ui/CheckDraft";
import { Connect } from "../ui/Connect";
import { Logo } from "../ui/Logo";
import { RunScore } from "../ui/Score";
import { Demo } from "./Demo";
import { Clip, WatchFilm } from "./Film";
import { Questions } from "./Questions";
import { SampleLink } from "./SampleLink";

const GITHUB = "https://github.com/Tushar-exists/Praman-new";

const TECHNIQUES = [
  ["Word search", "Finds the same words. Best for names, codes and numbers."],
  ["Meaning search", "Finds the same meaning in other words. It works across languages too, but misses more there."],
  ["Rank fusion", "Joins the lists of all searches. It runs by itself when two or more are on."],
  ["Reranking", "A second model reads the question with each passage, and reorders them."],
  ["Second look", "When the best passage looks weak, compares 30 more before giving up."],
  ["Knowledge graph", "An experiment: follows links between things. In our own test it made no difference, so it starts off."],
  ["Outline search", "An experiment: finds the right section by its headings and its text. On 1,800 questions about 6 textbooks it made no clear difference, so it starts off."],
  ["Limit on wrong answers", "Answers less often, until your own test proves the limit you set."],
  ["Hidden orders", "Holds back passages that try to give orders to the AI, until you decide."],
];

const ON_A_FOLDER = `uvx --torch-backend cpu --from ${GITHUB}/releases/download/v0.2.1/praman-0.2.1-py3-none-any.whl python -m praman ~/contracts`;
const RUN_IT = `git clone ${GITHUB}
cd Praman-new
docker compose up`;

export function Home() {
  const sample = useData<Sample>("", "/sample");
  return (
    <div lang="en" className="overflow-x-clip">
      <title>Praman: answers with proof, from your documents</title>
      <Header />
      <main>
        <div className="px-4 pt-14 pb-4 text-center sm:pt-20">
          <h1 className="mx-auto max-w-4xl text-5xl leading-[1.02] font-semibold sm:text-7xl">
            Every answer, with its proof.
          </h1>
          <p className="mx-auto mt-6 max-w-xl text-lg text-balance text-soft">
            Ask your documents and get the exact words that answer you, with the source. Then test it on your own
            files, and see how often it is right.
          </p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <a {...to("/new")} className={look("main", true)}>
              Create a key
            </a>
            <button
              type="button"
              onClick={() => {
                choose(SAMPLE.id);
                go("/app/ask");
              }}
              className={look("line", true)}
            >
              Try the sample
            </button>
            <WatchFilm />
          </div>
        </div>
        <div className="min-h-[46rem] px-4">
          <Ready from={sample}>{(found) => <Demo sample={found} />}</Ready>
        </div>

        <Part
          title="Know how often it is right"
          about="Praman tries questions with known answers and shows what happened to each one. This is the real result for the sample: 50 hard questions in 11 languages."
        >
          <SampleScore />
        </Part>

        <Part title="Connect it in one paste" about="Three ways in. All of them use the same key.">
          <Connect />
        </Part>

        <Part
          title="Switches that really switch"
          about="Turn a technique off and it doesn't run. Every answer lists the steps that did, and how long each one took."
        >
          <Clip
            name="switch"
            about="Reranking is turned off in the settings. The steps under the next answer no longer list it."
          />
          <dl className="mt-10 grid border-t border-line sm:grid-cols-2 sm:gap-x-10">
            {TECHNIQUES.map(([name, about]) => (
              <div key={name} className="border-b border-line py-5">
                <dt className="font-medium">{name}</dt>
                <dd className="mt-1 text-[15px] text-soft">{about}</dd>
              </div>
            ))}
          </dl>
        </Part>

        <Part
          title="Check a quote"
          about="Paste a text, and Praman looks up every quote in it word for word. No AI is used for this. It runs live here, against NASA's press kit for Apollo 11."
        >
          <CheckDraft secret={SAMPLE.secret} start={SAMPLE_DRAFT} auto />
        </Part>

        <Part
          title="Run it yourself"
          about="Free and open source. Point it at a folder, and it keeps up when a file changes. Your documents never leave your machine, and no GPU is needed."
        >
          <div className="space-y-4">
            <Code title="On a folder, with uv" text={ON_A_FOLDER} wrap />
            <Code title="As a server, with Docker" text={RUN_IT} />
          </div>
          <a
            href={GITHUB}
            className="mt-5 inline-flex items-center gap-1 text-sm font-medium underline decoration-ink/25 underline-offset-4 hover:decoration-ink"
          >
            Read the code on GitHub <ArrowUpRight className="size-4" aria-hidden />
          </a>
        </Part>

        <Part title="Before you depend on it" about="Short answers to what people should ask first.">
          <Questions />
        </Part>

        <section className="mt-16 border-t border-line px-4 py-20 text-center sm:mt-24 sm:py-28">
          <h2 className="mx-auto max-w-2xl text-4xl font-semibold sm:text-5xl">Ask your documents something hard.</h2>
          <a {...to("/new")} className={`${look("main", true)} mt-8`}>
            Create a key
          </a>
        </section>
      </main>
      <footer className="border-t border-line px-4">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 py-8 text-sm text-soft">
          <Logo />
          <nav aria-label="Footer" className="flex flex-wrap gap-6">
            <a href="/docs" className="hover:text-ink">
              API reference
            </a>
            <a href="/llms.txt" className="hover:text-ink">
              llms.txt
            </a>
            <a {...to("/privacy")} className="hover:text-ink">
              Privacy
            </a>
            <a href={GITHUB} className="hover:text-ink">
              GitHub
            </a>
          </nav>
        </div>
      </footer>
    </div>
  );
}

function Header() {
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-white/90 px-4 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between">
        <a {...to("/")} aria-label="Praman, home page">
          <Logo />
        </a>
        <nav aria-label="Main" className="flex items-center gap-1 sm:gap-5">
          <a href="/docs" className={`${look("bare")} max-sm:hidden`}>
            API
          </a>
          <a href={GITHUB} className={`${look("bare")} max-sm:hidden`}>
            GitHub
          </a>
          <a {...to("/app")} className={look("bare")}>
            Dashboard
          </a>
          <a {...to("/new")} className={look("main")}>
            Create a key
          </a>
        </nav>
      </div>
    </header>
  );
}

function Part({ title, about, children }: { title: string; about: string; children: ReactNode }) {
  return (
    <section className="mt-16 border-t border-line px-4 pt-14 sm:mt-24 sm:pt-20">
      <div className="mx-auto grid max-w-6xl gap-x-16 gap-y-8 lg:grid-cols-[20rem_1fr]">
        <div>
          <h2 className="text-3xl leading-tight font-semibold">{title}</h2>
          <p className="mt-3 text-[15px] text-soft">{about}</p>
        </div>
        <div className="min-w-0">{children}</div>
      </div>
    </section>
  );
}

function SampleScore() {
  const runs = useData<Runs>(SAMPLE.secret, "/runs");
  return (
    <Ready from={runs}>
      {({ runs: all }) => {
        const first = all.find((run) => run.version === 1);
        return (
          first && (
            <>
              <RunScore secret={SAMPLE.secret} run={first} />
              <p className="mt-5 text-sm">
                <SampleLink path="/app/evals">
                  See every question <ArrowRight className="size-4" aria-hidden />
                </SampleLink>
              </p>
            </>
          )
        );
      }}
    </Ready>
  );
}
