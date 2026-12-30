import {
  FileText,
  Gauge,
  History,
  type LucideIcon,
  MessageSquareText,
  Plug,
  Plus,
  Share2,
  SquareCheckBig,
} from "lucide-react";
import { type ComponentType, createContext, useContext, useState } from "react";
import type { KeyInfo } from "../api";
import { type Loaded, useData } from "../data";
import { choose, SAMPLE, type SavedKey, useKeys } from "../keys";
import { go, to } from "../router";
import { Alarm, Button, look, Ready } from "../ui/basics";
import { Logo } from "../ui/Logo";
import { Ask } from "./Ask";
import { ConnectPage } from "./ConnectPage";
import { Documents } from "./Documents";
import { Evals } from "./Evals";
import { GraphPage } from "./GraphPage";
import { type Jobs, JobBar, useJobs } from "./jobs";
import { KeyMenu } from "./KeyMenu";
import { Overview } from "./Overview";
import { SettingsDialog } from "./SettingsDialog";
import { Versions } from "./Versions";

const PAGES: [path: string, name: string, icon: LucideIcon, page: ComponentType][] = [
  ["", "Overview", Gauge, Overview],
  ["/ask", "Ask", MessageSquareText, Ask],
  ["/documents", "Documents", FileText, Documents],
  ["/graph", "Graph", Share2, GraphPage],
  ["/evals", "Evals", SquareCheckBig, Evals],
  ["/versions", "Versions", History, Versions],
  ["/connect", "Connect", Plug, ConnectPage],
];

type Project = {
  secret: string;
  info: Loaded<KeyInfo>;
  readOnly: boolean;
  jobs: Jobs;
  openSettings: () => void;
  /** Loads everything again: every page shows something of the settings. */
  renew: () => void;
};
const Context = createContext<Project | null>(null);
export const useProject = () => useContext(Context)!;

export function Dashboard({ path }: { path: string }) {
  const { current } = useKeys();
  const [round, setRound] = useState(0);
  // A new key starts every page afresh, so nothing of another project stays on the screen.
  return <Project key={`${current.secret} ${round}`} saved={current} path={path} renew={() => setRound(round + 1)} />;
}

function Project({ saved, path, renew }: { saved: SavedKey; path: string; renew: () => void }) {
  const info = useData<KeyInfo>(saved.secret, "/key");
  const jobs = useJobs(saved.secret);
  const [settings, setSettings] = useState(false);
  const [, name, , Page] = PAGES.find(([end]) => `/app${end}` === path) ?? PAGES[0];
  const readOnly = saved.id === SAMPLE.id;
  const project = { secret: saved.secret, info, readOnly, jobs, renew, openSettings: () => setSettings(true) };

  return (
    <Context value={project}>
      <title>{`${name} · ${saved.name} · Praman`}</title>
      <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_1fr]">
        <aside className="border-line bg-wash max-lg:border-b lg:sticky lg:top-0 lg:h-dvh lg:border-r">
          <div className="flex h-full flex-col gap-4 p-4 max-lg:pb-0">
            <a {...to("/")} className="w-fit rounded px-2 py-1" aria-label="Praman, home page">
              <Logo />
            </a>
            <KeyPicker current={saved} />
            <nav aria-label="Dashboard" className="max-lg:-mx-4 max-lg:overflow-x-auto max-lg:px-4">
              <ul className="flex gap-0.5 lg:flex-col">
                {PAGES.map(([end, label, Icon]) => (
                  <li key={label}>
                    <a
                      {...to(`/app${end}`)}
                      aria-current={label === name ? "page" : undefined}
                      className="flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-sm text-soft transition-colors hover:text-ink aria-[current]:font-medium aria-[current]:text-ink max-lg:rounded-none max-lg:border-b-2 max-lg:border-transparent max-lg:aria-[current]:border-ink lg:aria-[current]:bg-ink/6"
                    >
                      <Icon className="size-4 max-lg:hidden" aria-hidden />
                      {label}
                    </a>
                  </li>
                ))}
              </ul>
            </nav>
            <JobBar />
          </div>
        </aside>
        <main className="min-w-0 px-4 py-8 sm:px-8 lg:px-12 lg:py-10">
          <div className="mx-auto max-w-5xl">
            {readOnly && <SampleNote />}
            <div className="mb-8 flex min-h-9 items-center justify-between gap-4">
              <h1 className="text-2xl font-semibold">{name}</h1>
              {!readOnly && <KeyMenu saved={saved} />}
            </div>
            <Ready from={info}>{() => <Page />}</Ready>
            {info.error && !readOnly && <LostKey />}
          </div>
        </main>
      </div>
      {settings && <SettingsDialog close={() => setSettings(false)} />}
    </Context>
  );
}

function KeyPicker({ current }: { current: SavedKey }) {
  const { keys } = useKeys();
  return (
    <div className="flex gap-1.5">
      <select
        aria-label="Key"
        value={current.id}
        onChange={(event) => choose(event.target.value)}
        className="h-9 min-w-0 flex-1 rounded-lg border border-line bg-white px-2 text-sm font-medium hover:border-ink/30"
      >
        {[...keys, SAMPLE].map((key) => (
          <option key={key.id} value={key.id}>
            {key.name}
          </option>
        ))}
      </select>
      <Button onClick={() => go("/new")} aria-label="Create or add a key" className="!px-2.5">
        <Plus className="size-4" aria-hidden />
      </Button>
    </div>
  );
}

function SampleNote() {
  return (
    <div className="mb-8 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-xl border border-line bg-wash px-4 py-3 text-sm">
      <p>
        <span className="font-medium">This is a sample.</span>{" "}
        <span className="text-soft">
          NASA's press kit for Apollo 11, with scores from real test runs. You can ask, but not change it.
        </span>
      </p>
      <a {...to("/new")} className={look("main")}>
        Create a key
      </a>
    </div>
  );
}

function LostKey() {
  return (
    <div className="mt-4">
      <Alarm>If this key was rotated or deleted, use the menu above to remove it from this browser.</Alarm>
    </div>
  );
}
