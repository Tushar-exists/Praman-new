import { ArrowRight } from "lucide-react";
import { type FormEvent, useState } from "react";
import { type About, call, type KeyInfo } from "./api";
import { useAction, useData } from "./data";
import { remember } from "./keys";
import { go, to } from "./router";
import { Alarm, Button, CopyButton, FIELD, Label } from "./ui/basics";
import { Logo } from "./ui/Logo";

export function NewKey() {
  const about = useData<About>("", "/about");
  const [name, setName] = useState("");
  const [secret, setSecret] = useState("");
  // `praman FOLDER` prints a link that holds the key. Only on this computer: elsewhere, a link could
  // lead somebody to upload their files into a stranger's project.
  const [old, setOld] = useState(() =>
    ["localhost", "127.0.0.1"].includes(location.hostname) && location.hash.startsWith("#pk_")
      ? location.hash.slice(1)
      : undefined,
  );
  const { busy, error, run } = useAction();

  const create = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      const made = await call<{ id: string; name: string; key: string }>("", "/keys", { body: { name } });
      remember({ id: made.id, name: made.name, secret: made.key });
      setSecret(made.key);
    });
  };
  const add = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      const found = await call<KeyInfo>(old!.trim(), "/key");
      remember({ id: found.id, name: found.name, secret: old!.trim() });
      go("/app/ask");
    });
  };

  return (
    <div className="flex min-h-dvh flex-col bg-canvas px-4">
      <title>Create a key · Praman</title>
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center">
        <a {...to("/")} aria-label="Praman, home page">
          <Logo />
        </a>
      </header>
      <main className="mx-auto mt-[9vh] mb-16 w-full max-w-md rounded-2xl border border-ink/8 bg-white p-7 shadow-sheet sm:p-9">
        {secret ? (
          <div className="enter space-y-6">
            <h1 className="text-3xl font-semibold">Your key is ready</h1>
            <p className="text-sm text-soft">
              Copy it now. The server keeps only a fingerprint of it, so it can't show it again.
            </p>
            <div className="flex items-center gap-2 rounded-xl border border-line p-2 pl-4">
              <code className="min-w-0 flex-1 truncate font-mono text-[13px]">{secret}</code>
              <CopyButton text={secret} />
            </div>
            <p className="text-sm text-soft">
              It is also saved in this browser. If you clear the browser's data, only your copy is left.
            </p>
            <Button kind="main" big className="w-full" onClick={() => go("/app/documents")}>
              Add documents <ArrowRight className="size-4" aria-hidden />
            </Button>
          </div>
        ) : old === undefined ? (
          <form className="space-y-6" onSubmit={create}>
            <h1 className="text-3xl font-semibold">Create a key</h1>
            <p className="text-sm text-soft">
              One key is one project, with its own documents. It's free, and you don't need an account.
            </p>
            <Label text="Name" hint="For example: Employee handbook">
              <input
                autoFocus
                required
                maxLength={80}
                value={name}
                onChange={(event) => setName(event.target.value)}
                className={`${FIELD} !h-11`}
              />
            </Label>
            <Alarm>{error}</Alarm>
            <Button kind="main" big type="submit" busy={busy} className="w-full">
              Create key
            </Button>
            {about.data?.public && (
              <p className="text-[13px] text-soft">
                This is a shared public server. Don't upload private documents: for those, run Praman yourself. Keys
                that nobody uses for {about.data.keep_days} days are deleted with their documents.
              </p>
            )}
            <Button kind="bare" className="!px-0" onClick={() => setOld("")}>
              I already have a key
            </Button>
          </form>
        ) : (
          <form className="space-y-6" onSubmit={add}>
            <h1 className="text-3xl font-semibold">Add a key you have</h1>
            <Label text="Key" hint="It starts with pk_ and is saved in this browser.">
              <input
                autoFocus
                required
                autoComplete="off"
                value={old}
                onChange={(event) => setOld(event.target.value)}
                className={`${FIELD} !h-11 font-mono`}
              />
            </Label>
            <Alarm>{error}</Alarm>
            <Button kind="main" big type="submit" busy={busy} className="w-full">
              Open project
            </Button>
            <Button kind="bare" className="!px-0" onClick={() => setOld(undefined)}>
              Create a new one instead
            </Button>
          </form>
        )}
      </main>
    </div>
  );
}
