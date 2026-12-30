import { BookOpen, ChevronsUpDown, CodeXml, Files, KeyRound, LoaderCircle, MessageSquareQuote, Plus, Target, TriangleAlert, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState, type ComponentType, type FormEvent } from "react";
import { api, create, Problem, sample, SAMPLE_KEY, wake, type Project, type Sample } from "./api";
import Accuracy from "./pages/Accuracy";
import Api from "./pages/Api";
import Ask from "./pages/Ask";
import Documents from "./pages/Documents";
import { load, save, type Saved } from "./saved";
import { Button, Mark, Modal } from "./ui";

export interface View {
  project: Project;
  apiKey: string;
  ready: Sample | null;
  busy: boolean;
  run: (label: string, work: () => Promise<unknown>) => Promise<void>;
  refresh: () => Promise<void>;
}

const REPO = "https://github.com/Tushar-exists/Praman";
const PAGES: { id: string; label: string; icon: LucideIcon; view: ComponentType<View> }[] = [
  { id: "accuracy", label: "Accuracy", icon: Target, view: Accuracy },
  { id: "ask", label: "Ask", icon: MessageSquareQuote, view: Ask },
  { id: "documents", label: "Documents", icon: Files, view: Documents },
  { id: "api", label: "API", icon: KeyRound, view: Api },
];
const SAMPLE: Saved = { name: "Kavach docs", key: SAMPLE_KEY };
const current = () => PAGES.find((p) => p.id === location.hash.slice(1)) ?? PAGES[0];

export default function App() {
  const [saved, setSaved] = useState(load);
  const [open, setOpen] = useState<Saved>(() => load().at(-1) ?? SAMPLE);
  const [page, setPage] = useState(current);
  const [project, setProject] = useState<Project | null>(null);
  const [ready, setReady] = useState<Sample | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [naming, setNaming] = useState(false);

  useEffect(() => {
    const follow = () => { setPage(current()); setError(""); scrollTo(0, 0); };
    addEventListener("hashchange", follow);
    wake();
    return () => removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => save(saved), [saved]);
  useEffect(() => { document.title = `${page.label} · Praman`; }, [page]);

  const refresh = useCallback(async () => {
    if (open.key === SAMPLE_KEY) {
      const found = await sample();
      setReady(found);
      setProject(found.project);
    } else setProject(await api(open.key).project());
  }, [open]);

  const run: View["run"] = useCallback(async (label, work) => {
    setBusy(label);
    setError("");
    try {
      await work();
    } catch (problem) {
      setError((problem as Error).message);
      if (problem instanceof Problem && problem.code === 401) {
        setSaved((all) => all.filter((p) => p.key !== open.key));
        setOpen(SAMPLE);
      }
    }
    setBusy("");
  }, [open]);

  useEffect(() => { setProject(null); run("Opening", refresh); }, [refresh, run]);

  const start = (name: string) => {
    setNaming(false);
    run("Creating your project", async () => {
      const { key } = await create(name);
      setSaved((all) => [...all, { name, key }]);
      setOpen({ name, key });
      location.hash = "documents";
    });
  };
  const { view: Page } = page;
  const picker = (
    <label className="relative block"><span className="sr-only">Project</span>
      <select value={open.key} onChange={(e) => (e.target.value ? setOpen([SAMPLE, ...saved].find((p) => p.key === e.target.value)!) : setNaming(true))}
        className="h-10 w-full appearance-none truncate rounded-md border border-line bg-white pr-9 pl-3 font-medium transition-colors duration-100 hover:border-[#c3c5c0]">
        <option value={SAMPLE_KEY}>Kavach docs</option>
        {saved.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
        <option value="">New project…</option>
      </select><ChevronsUpDown size={16} className="pointer-events-none absolute top-3 right-3 text-soft" /></label>
  );

  return (
    <div className="min-h-dvh md:pl-56">
      <nav aria-label="Main" className="fixed inset-y-0 left-0 z-20 flex w-56 flex-col border-r border-line bg-wash p-3 max-md:hidden">
        <a href="#accuracy" className="mb-4 flex h-9 items-center gap-2.5 px-2 text-lg font-semibold"><Mark />Praman</a>
        <div className="mb-5">{picker}</div>
        <ul className="grid gap-0.5">{PAGES.map((p) => (
          <li key={p.id}><a href={`#${p.id}`} aria-current={p === page ? "page" : undefined} className="flex h-9 items-center gap-3 rounded-md px-2.5 text-soft transition-colors duration-100 hover:text-ink aria-[current]:bg-white aria-[current]:font-medium aria-[current]:text-ink aria-[current]:shadow-[0_0_0_1px_var(--color-line)]"><p.icon size={17} />{p.label}</a></li>
        ))}</ul>
        <ul className="mt-auto grid gap-0.5 text-soft">
          <li><a className="flex h-9 items-center gap-3 px-2.5 hover:text-ink" href={`${REPO}/blob/main/docs/DESIGN.md`}><BookOpen size={17} />Design notes</a></li>
          <li><a className="flex h-9 items-center gap-3 px-2.5 hover:text-ink" href={REPO}><CodeXml size={17} />Source code</a></li>
        </ul>
      </nav>
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
        {PAGES.map((p) => <a key={p.id} href={`#${p.id}`} aria-current={p === page ? "page" : undefined} className="flex h-16 flex-col items-center justify-center text-[12px] leading-5 text-soft aria-[current]:font-medium aria-[current]:text-ink"><p.icon size={20} />{p.label}</a>)}
      </nav>

      <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b border-line bg-white px-4 md:px-8">
        <h1 className="text-base font-semibold max-md:hidden">{page.label}</h1>
        <div className="flex min-w-0 flex-1 items-center gap-2.5 md:hidden"><Mark /><div className="min-w-0 flex-1">{picker}</div></div>
        <span role="status" className="flex items-center gap-2 text-soft max-md:hidden">{busy && <><LoaderCircle size={16} className="animate-spin" />{busy}</>}</span>
        <Button look="main" icon={Plus} className="ml-auto max-md:w-9 max-md:px-0!" aria-label="Use your documents" onClick={() => setNaming(true)}><span className="max-md:hidden">Use your documents</span></Button>
      </header>

      <main className="mx-auto max-w-[1216px] px-4 pt-6 pb-28 md:px-8 md:pt-8 md:pb-16">
        {busy && <p className="mb-4 flex items-center gap-2 text-soft md:hidden"><LoaderCircle size={16} className="animate-spin" />{busy}</p>}
        {error && <p role="alert" className="mb-6 flex items-center gap-2 rounded-lg bg-bad/8 px-4 py-3 text-bad"><TriangleAlert size={16} className="shrink-0" />{error}</p>}
        {project && <Page key={project.id} project={project} apiKey={open.key} ready={ready} busy={!!busy} run={run} refresh={refresh} />}
      </main>
      {naming && <NewProject onClose={() => setNaming(false)} onStart={start} />}
    </div>
  );
}

function NewProject({ onClose, onStart }: { onClose: () => void; onStart: (name: string) => void }) {
  const [name, setName] = useState("");
  const submit = (event: FormEvent) => { event.preventDefault(); if (name.trim()) onStart(name.trim()); };
  return (
    <Modal label="New project" onClose={onClose}>
      <form className="grid gap-4 p-6" onSubmit={submit}>
        <h2 className="text-xl font-semibold">New project</h2>
        <input autoFocus className="field h-11" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} placeholder="Leave policy" aria-label="Project name" />
        <Button look="main" type="submit" disabled={!name.trim()}>Create</Button>
        <p className="text-[13px] text-soft">This is a free demo server. Projects here are temporary, so don't upload anything private.</p>
      </form>
    </Modal>
  );
}
