import { Trash2, TriangleAlert, Upload } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";
import { type Change, call, type Doc } from "../api";
import { useAction, useData } from "../data";
import { to } from "../router";
import { Ago, Alarm, Button, Fold, look, Panel, Ready } from "../ui/basics";
import { count } from "../ui/text";
import { useProject } from "./Shell";

type Added = { name: string; passages: number; seconds: number };

export function Documents() {
  const { secret, readOnly } = useProject();
  const documents = useData<Doc[]>(secret, "/documents");
  const changes = useData<Change[]>(secret, "/documents/changes");
  const reload = async () => void (await Promise.all([documents.reload(), changes.reload()]));
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[1fr_18rem]">
      <div className="space-y-5">
        {!readOnly && <Drop reload={reload} />}
        <Ready from={documents}>
          {(all) =>
            all.length > 0 && (
              <Panel title={count(all.length, "document")} flush>
                <ul className="divide-y divide-ink/8">
                  {all.map((one) => (
                    <Row key={one.id} document={one} reload={reload} />
                  ))}
                </ul>
              </Panel>
            )
          }
        </Ready>
      </div>
      <Panel title="Changes">
        {changes.data?.length ? (
          <Changes all={changes.data} />
        ) : (
          <p className="text-[13px] text-soft">Every added, replaced or deleted document is listed here.</p>
        )}
      </Panel>
    </div>
  );
}

const SOME = 8;

function Changes({ all }: { all: Change[] }) {
  const [more, setMore] = useState(false);
  return (
    <>
      <ol className="space-y-3 text-[13px]">
        {(more ? all : all.slice(0, SOME)).map((change) => (
          <li key={change.id}>
            <p className="break-words">
              <span className="text-soft">{SAY[change.action]}</span> <span className="font-medium">{change.name}</span>
            </p>
            <p className="text-xs text-soft">
              <Ago at={change.at} />
            </p>
          </li>
        ))}
      </ol>
      {all.length > SOME && !more && (
        <Button kind="bare" className="mt-3 !px-0 hover:!bg-transparent" onClick={() => setMore(true)}>
          Show {all.length - SOME} more
        </Button>
      )}
    </>
  );
}

const SAY: Record<string, string> = {
  added: "Added",
  replaced: "Replaced",
  deleted: "Deleted",
  trusted: "Allowed held-back passages of",
};

function Drop({ reload }: { reload: () => Promise<void> }) {
  const { secret } = useProject();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [now, setNow] = useState("");
  const [added, setAdded] = useState<Added[]>([]);
  const { busy, error, run } = useAction();

  const done = added.length > 0 && !busy;

  const upload = (files: FileList) =>
    run(async () => {
      setAdded([]);
      for (const file of files) {
        setNow(file.name);
        const path = `/documents?name=${encodeURIComponent(file.name)}`;
        const one = await call<Added>(secret, path, { body: file });
        setAdded((before) => [...before, one]);
        await reload();
      }
    });

  return (
    <section
      onDragOver={(event: DragEvent) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event: DragEvent) => {
        event.preventDefault();
        setOver(false);
        if (!busy) upload(event.dataTransfer.files);
      }}
      className={`rounded-xl border border-dashed px-6 py-9 text-center transition-colors ${over ? "border-ink bg-white" : "border-ink/20 bg-white/50"}`}
    >
      <Button kind={done ? "line" : "main"} busy={busy} onClick={() => input.current!.click()}>
        {!busy && <Upload className="size-4" aria-hidden />}
        {busy ? "Reading" : "Upload files"}
      </Button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept=".pdf,.docx,.txt,.md,.markdown"
        onChange={(event) => {
          if (event.target.files?.length) upload(event.target.files);
          event.target.value = "";
        }}
      />
      <div aria-live="polite" className="mt-3 space-y-1 text-sm text-soft">
        {busy ? (
          <p className="waiting">Reading {now}. A long PDF takes a minute or two.</p>
        ) : (
          <p>Or drop them here. PDF, Word, text or Markdown, up to 10 MB each. The same name replaces a file.</p>
        )}
        {added.map((one) => (
          <p key={one.name} className="enter text-ink">
            {one.name}: {count(one.passages, "passage")} in {one.seconds} s
          </p>
        ))}
        <Alarm>{error}</Alarm>
        {done && (
          <p className="enter flex justify-center gap-2 pt-3">
            <a {...to("/app/ask")} className={look("main")}>
              Ask it something
            </a>
            <a {...to("/app/connect")} className={look("line")}>
              Connect
            </a>
          </p>
        )}
      </div>
    </section>
  );
}

function Row({ document, reload }: { document: Doc; reload: () => Promise<void> }) {
  const { secret, readOnly } = useProject();
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useAction();
  const remove = () =>
    run(async () => {
      await call(secret, `/documents/${document.id}`, { method: "DELETE" });
      await reload();
    });
  return (
    <li className="px-5 py-3.5 text-[13px]">
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
        <Kind name={document.name} />
        <div className="min-w-0 flex-1">
          <p className="font-medium break-words">{document.name}</p>
          <p className="text-soft">
            {count(document.passages, "passage")} · <Ago at={document.created} />
          </p>
        </div>
        {!readOnly &&
          (sure ? (
            <span className="flex gap-2">
              <Button onClick={() => setSure(false)}>Keep</Button>
              <Button kind="main" busy={busy} onClick={remove}>
                Delete
              </Button>
            </span>
          ) : (
            <Button kind="bare" aria-label={`Delete ${document.name}`} onClick={() => setSure(true)}>
              <Trash2 className="size-4" aria-hidden />
            </Button>
          ))}
      </div>
      <Alarm>{error}</Alarm>
      {document.orders > 0 && <Orders document={document} reload={reload} />}
    </li>
  );
}

const Kind = ({ name }: { name: string }) => (
  <span
    aria-hidden
    className="grid h-10 w-8 shrink-0 place-items-end rounded-[5px] border border-ink/15 bg-white p-1 font-mono text-[9px] leading-none font-medium text-soft"
  >
    {name.split(".").pop()!.slice(0, 3).toUpperCase()}
  </span>
);

/** Passages that seem to be written for the AI, not for people. They stay out until allowed. */
function Orders({ document, reload }: { document: Doc; reload: () => Promise<void> }) {
  const { secret, readOnly } = useProject();
  const passages = useData<string[]>(secret, `/documents/${document.id}/orders`);
  const { busy, error, run } = useAction();
  const n = count(document.orders, "passage");
  if (document.trusted) {
    return <p className="mt-2 text-[13px] text-soft">You allowed {n} that seemed to hold orders for the AI.</p>;
  }
  return (
    <div className="mt-3 rounded-lg border border-ink/25 p-4">
      <p className="flex gap-2 font-medium">
        <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
        {n} in this file may hold orders for the AI
      </p>
      <p className="mt-1 text-soft">
        They are left out of every search, so nobody can steer your answers through this file. Read them, then
        decide.
      </p>
      <Fold className="mt-3" label={<span className="font-medium">Read them</span>}>
        <ul className="mt-2 max-h-72 space-y-3 overflow-auto border-l border-line pl-4 text-soft">
          {passages.data?.map((text) => (
            <li key={text} dir="auto" className="whitespace-pre-line">
              {text}
            </li>
          ))}
        </ul>
      </Fold>
      {!readOnly && (
        <Button
          className="mt-3"
          busy={busy}
          onClick={() =>
            run(async () => {
              await call(secret, `/documents/${document.id}/trust`, { method: "POST" });
              await reload();
            })
          }
        >
          They are fine, search them
        </Button>
      )}
      <Alarm>{error}</Alarm>
    </div>
  );
}

