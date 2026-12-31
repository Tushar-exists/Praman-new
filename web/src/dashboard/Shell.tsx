import {
  Check,
  ChevronsUpDown,
  FileText,
  History,
  LayoutGrid,
  type LucideIcon,
  Plug,
  Plus,
  Search,
  Share2,
  SquareCheckBig,
  TextQuote,
} from "lucide-react";
import { type ComponentType, createContext, useContext, useEffect, useRef, useState } from "react";
import type { KeyInfo } from "../api";
import { type Loaded, useData } from "../data";
import { choose, SAMPLE, type SavedKey, useKeys } from "../keys";
import { go, to } from "../router";
import { Alarm, Chip, Empty, look, Ready } from "../ui/basics";
import { Logo } from "../ui/Logo";
import { Ask } from "./Ask";
import { CheckPage } from "./CheckPage";
import { ConnectPage } from "./ConnectPage";
import { Documents } from "./Documents";
import { Evals } from "./Evals";
import { GraphPage } from "./GraphPage";
import { JobBar, type Jobs, useJobs } from "./jobs";
import { KeyMenu } from "./KeyMenu";
import { Overview } from "./Overview";
import { SettingsDialog } from "./SettingsDialog";
import { Versions } from "./Versions";

type Page = [path: string, name: string, icon: LucideIcon, page: ComponentType];
const GROUPS: [name: string, pages: Page[]][] = [
  [
    "",
    [
      ["", "Overview", LayoutGrid, Overview],
      ["/check", "Check quotes", TextQuote, CheckPage],
      ["/ask", "Ask", Search, Ask],
    ],
  ],
  [
    "Knowledge",
    [
      ["/documents", "Documents", FileText, Documents],
      ["/graph", "Graph", Share2, GraphPage],
    ],
  ],
  [
    "Quality",
    [
      ["/evals", "Evals", SquareCheckBig, Evals],
      ["/versions", "Versions", History, Versions],
    ],
  ],
  ["Use it", [["/connect", "Connect", Plug, ConnectPage]]],
];
const PAGES = GROUPS.flatMap(([, pages]) => pages);

const LOST: Page = [
  "",
  "Page not found",
  Search,
  () => <Empty title="There is no page here">Choose one from the menu.</Empty>,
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
  return (
    <Project key={`${current.secret} ${round}`} saved={current} path={path} renew={() => setRound(round + 1)} />
  );
}

function Project({ saved, path, renew }: { saved: SavedKey; path: string; renew: () => void }) {
  const info = useData<KeyInfo>(saved.secret, "/key");
  const jobs = useJobs(saved.secret);
  const [settings, setSettings] = useState(false);
  const [, name, , Page] = PAGES.find(([end]) => `/app${end}` === path) ?? LOST;
  const readOnly = saved.id === SAMPLE.id;
  const project = { secret: saved.secret, info, readOnly, jobs, renew, openSettings: () => setSettings(true) };

  // On a phone the menu is wider than the screen.
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    const at = nav.current!.querySelector<HTMLElement>("[aria-current]");
    if (at) nav.current!.scrollLeft = at.offsetLeft - (nav.current!.clientWidth - at.clientWidth) / 2;
  }, [name]);

  return (
    <Context value={project}>
      <title>{`${name} · ${saved.name} · Praman`}</title>
      <div className="min-h-dvh bg-canvas lg:grid lg:grid-cols-[14.5rem_1fr]">
        <aside className="lg:sticky lg:top-0 lg:h-dvh">
          <div className="flex h-full flex-col p-3 max-lg:pb-0">
            <div className="flex items-center gap-2 lg:flex-col lg:items-stretch lg:gap-3">
              <a {...to("/")} className="w-fit rounded-md px-2 py-1.5" aria-label="Praman, home page">
                <Logo className="h-[22px]" />
              </a>
              <KeyPicker current={saved} />
            </div>
            <nav ref={nav} aria-label="Dashboard" className="relative max-lg:-mx-3 max-lg:overflow-x-auto max-lg:px-3 lg:mt-3">
              <div className="flex lg:flex-col lg:gap-4">
                {GROUPS.map(([group, pages]) => (
                  <div key={group}>
                    {group && <p className="px-2.5 pb-1 text-xs text-soft max-lg:hidden">{group}</p>}
                    <ul className="flex lg:flex-col lg:gap-px">
                      {pages.map(([end, label, Icon]) => (
                        <li key={label}>
                          <a
                            {...to(`/app${end}`)}
                            aria-current={label === name ? "page" : undefined}
                            className="group flex h-8 items-center whitespace-nowrap gap-2.5 px-2.5 text-[13px] font-medium text-ink/65 transition-colors hover:text-ink aria-[current]:text-ink max-lg:h-10 max-lg:border-b-2 max-lg:border-transparent max-lg:aria-[current]:border-ink lg:rounded-lg lg:hover:bg-ink/4 lg:aria-[current]:bg-white lg:aria-[current]:shadow-lift"
                          >
                            <Icon
                              className="size-4 text-ink/40 group-hover:text-ink/70 group-aria-[current]:text-ink max-lg:hidden"
                              aria-hidden
                            />
                            {label}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </nav>
            <JobBar />
          </div>
        </aside>
        <main className="min-w-0 lg:py-2 lg:pr-2">
          <div className="min-h-full bg-wash lg:rounded-2xl lg:border lg:border-ink/8 lg:shadow-lift">
            <header className="sticky top-0 z-10 flex h-14 items-center gap-3 border-b border-ink/8 bg-wash/90 px-4 backdrop-blur sm:px-8 lg:top-0 lg:rounded-t-2xl">
              <h1 className="text-[15px] font-semibold !tracking-tight">{name}</h1>
              {readOnly && <Chip>Sample, read only</Chip>}
              <div className="ml-auto flex items-center gap-2">
                {info.data && (
                  <button
                    type="button"
                    onClick={project.openSettings}
                    className={`${look("bare")} max-sm:hidden`}
                    aria-label={`Settings, version ${info.data.active_version} in use`}
                  >
                    <span className="size-1.5 rounded-full bg-ink" aria-hidden />
                    Version {info.data.active_version}
                  </button>
                )}
                {readOnly ? (
                  <a {...to("/new")} className={look("main")}>
                    Use your own<span className="max-sm:hidden"> documents</span>
                  </a>
                ) : (
                  <KeyMenu saved={saved} />
                )}
              </div>
            </header>
            <div className="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-8">
              <Ready from={info}>{() => <Page />}</Ready>
              {info.error && !readOnly && (
                <div className="mt-4">
                  <Alarm>If this key was rotated or deleted, use the menu above to remove it from this browser.</Alarm>
                </div>
              )}
            </div>
          </div>
        </main>
      </div>
      {settings && <SettingsDialog close={() => setSettings(false)} />}
    </Context>
  );
}

function KeyPicker({ current }: { current: SavedKey }) {
  const { keys } = useKeys();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const escape = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    addEventListener("keydown", escape);
    return () => removeEventListener("keydown", escape);
  }, [open]);
  const row = "flex h-9 w-full items-center gap-2.5 rounded-lg px-2 text-left text-[13px] font-medium hover:bg-ink/5";
  return (
    <div
      className="relative min-w-0 max-lg:ml-auto"
      onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && setOpen(false)}
    >
      <button
        type="button"
        aria-expanded={open}
        aria-label={`Project: ${current.name}. Change it`}
        onClick={() => setOpen(!open)}
        className="flex h-10 w-full items-center gap-2.5 rounded-xl border border-ink/10 bg-white pr-2.5 pl-2 text-left text-[13px] font-medium shadow-lift transition-colors hover:border-ink/20"
      >
        <Initial name={current.name} />
        <span className="min-w-0 flex-1 truncate">{current.name}</span>
        <ChevronsUpDown className="size-3.5 text-soft" aria-hidden />
      </button>
      {open && (
        <div className="pop absolute right-0 left-0 z-20 mt-1.5 min-w-56 rounded-xl border border-ink/10 bg-white p-1.5 shadow-float max-lg:left-auto">
          <ul className="max-h-72 overflow-auto">
            {[...keys, SAMPLE].map((key) => (
              <li key={key.id}>
                <button type="button" className={row} onClick={() => choose(key.id)}>
                  <Initial name={key.name} />
                  <span className="min-w-0 flex-1 truncate">{key.name}</span>
                  {key.id === current.id && <Check className="size-4" aria-label="chosen" />}
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className={`${row} mt-1.5 border-t border-ink/8`} onClick={() => go("/new")}>
            <Plus className="mx-0.5 size-4 text-soft" aria-hidden />
            New project
          </button>
        </div>
      )}
    </div>
  );
}

const Initial = ({ name }: { name: string }) => (
  <span aria-hidden className="grid size-6 shrink-0 place-items-center rounded-md bg-ink text-[11px] font-semibold text-white">
    {[...name.replace("Sample: ", "")][0]?.toLocaleUpperCase()}
  </span>
);
