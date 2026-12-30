import { FileText, FileUp, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../api";
import type { View } from "../App";
import { Button, look } from "../ui";

export default function Documents({ project, apiKey, busy, run, refresh }: View) {
  const picker = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const { documents, read_only } = project;
  const add = (list: FileList | null) => {
    // Copied first: the browser empties the list as soon as the picker is reset.
    const files = [...(list ?? [])];
    if (files.length) run("Reading your documents", async () => {
      try { for (const file of files) await api(apiKey).upload(file); } finally { await refresh(); }
    });
  };
  return (
    <>
      {!read_only && (
        <button type="button" disabled={busy} onClick={() => picker.current?.click()} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}
          className={`mb-8 flex w-full flex-col items-center gap-1 rounded-lg border-2 border-dashed px-6 py-12 transition-colors duration-100 hover:border-ink ${over ? "border-ink bg-wash" : "border-line"}`}>
          <FileUp size={26} className="mb-2" /><b className="text-base font-semibold">Add documents</b><span className="text-soft">PDF, text or Markdown, up to 5 MB each</span>
        </button>
      )}
      <input ref={picker} type="file" hidden multiple accept=".pdf,.txt,.md" onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
      {documents.length > 0 && (
        <table className="table"><thead><tr><th>Document</th><th className="text-right!">Passages</th>{!read_only && <th className="w-14" />}</tr></thead>
          <tbody>{documents.map((d) => (
            <tr key={d.id}><td><span className="flex items-center gap-3 font-medium"><FileText size={18} className="shrink-0 text-soft" />{d.name}</span></td><td className="text-right">{d.passages}</td>{!read_only && <td className="text-right"><Button look="quiet" icon={Trash2} aria-label={`Delete ${d.name}`} disabled={busy} onClick={() => run("Deleting", async () => { await api(apiKey).removeDocument(d.id); await refresh(); })} /></td>}</tr>
          ))}</tbody></table>
      )}
      {documents.length > 0 && !read_only && <a className={`${look("main")} mt-6`} href="#accuracy">Test the answers</a>}
    </>
  );
}
