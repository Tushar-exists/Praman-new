import { Trash2, TriangleAlert, Upload } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";
import { type Change, call, type Doc } from "../api";
import { useAction, useData } from "../data";
import { Alarm, Button, Ready } from "../ui/basics";
import { count, when } from "../ui/text";
import { useProject } from "./Shell";

type Added = { name: string; passages: number; seconds: number };

export function Documents() {
  const { secret, readOnly } = useProject();
  const documents = useData<Doc[]>(secret, "/documents");
  const changes = useData<Change[]>(secret, "/documents/changes");
  const reload = async () => void (await Promise.all([documents.reload(), changes.reload()]));
  return (
    <div className="space-y-10">
      {!readOnly && <Drop reload={reload} />}
      <Ready from={documents}>
        {(all) =>
          all.length > 0 && (
            <ul className="divide-y divide-line border-y border-line">
              {all.map((one) => (
                <Row key={one.id} document={one} reload={reload} />
              ))}
            </ul>
          )
        }
      </Ready>
      {Boolean(changes.data?.length) && (
        <section>
          <h2 className="mb-3 text-base font-semibold">Changes</h2>
          <ul className="space-y-2 text-sm">
            {changes.data!.map((change) => (
              <li key={change.id} className="flex flex-wrap justify-between gap-x-6">
                <span>
                  <span className="text-soft">{SAY[change.action]}</span> {change.name}
                </span>
                <span className="text-[13px] text-soft">{when(change.at)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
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
      className={`rounded-xl border border-dashed px-6 py-10 text-center transition-colors ${over ? "border-ink bg-wash" : "border-ink/20"}`}
    >
      <Button kind="main" busy={busy} onClick={() => input.current!.click()}>
        {!busy && <Upload className="size-4" aria-hidden />}
        {busy ? "Reading" : "Upload files"}
      </Button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept=".pdf,.txt,.md,.markdown"
        onChange={(event) => {
          if (event.target.files?.length) upload(event.target.files);
          event.target.value = "";
        }}
      />
      <div aria-live="polite" className="mt-3 space-y-1 text-sm text-soft">
        {busy ? (
          <p className="waiting">Reading {now}. A long PDF takes a minute or two.</p>
        ) : (
          <p>Or drop them here. PDF, text or Markdown, up to 10 MB each. The same name replaces a file.</p>
        )}
        {added.map((one) => (
          <p key={one.name} className="enter text-ink">
            {one.name}: {count(one.passages, "passage")} in {one.seconds} s
          </p>
        ))}
        <Alarm>{error}</Alarm>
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
    <li className="py-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <p className="font-medium break-words">{document.name}</p>
          <p className="text-[13px] text-soft">
            {count(document.passages, "passage")}, {when(document.created)}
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
      <details className="mt-3">
        <summary className="font-medium">Read them</summary>
        <ul className="mt-2 max-h-72 space-y-3 overflow-auto border-l border-line pl-4 text-soft">
          {passages.data?.map((text) => (
            <li key={text} dir="auto" className="whitespace-pre-line">
              {text}
            </li>
          ))}
        </ul>
      </details>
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

