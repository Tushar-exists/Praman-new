import { Check, Copy, Eye, EyeOff } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { SAMPLE_KEY, SERVER } from "../api";
import type { View } from "../App";
import { highlight } from "../highlight";
import { snippets } from "../snippets";
import { Button, Choice, Section } from "../ui";

const CALLS = [["POST", "/v1/documents", "Add a file"], ["POST", "/v1/ask", "Get an answer and its proof"], ["POST", "/v1/tests", "Add a test question"], ["POST", "/v1/report", "Measure how often it's right"], ["PATCH", "/v1/report", "Limit wrong answers"]];
const HIDDEN = "YOUR_KEY";

export default function Api({ apiKey }: View) {
  const [language, setLanguage] = useState<keyof ReturnType<typeof snippets>>("Python");
  const [seen, setSeen] = useState(false);
  const own = apiKey !== SAMPLE_KEY;
  const code = snippets(SERVER, own ? HIDDEN : SAMPLE_KEY)[language];
  const html = useMemo(() => highlight(language, code), [language, code]);
  return (
    <>
      {own && <div className="mb-8 flex h-14 items-center gap-1 rounded-lg border border-line pr-2 pl-5"><span className="mr-3 font-medium">Your key</span><code className="min-w-0 flex-1 truncate">{seen ? apiKey : "•".repeat(24)}</code><Button look="quiet" icon={seen ? EyeOff : Eye} aria-label={seen ? "Hide the key" : "Show the key"} onClick={() => setSeen(!seen)} /><CopyButton text={apiKey} /></div>}
      <div className="overflow-hidden rounded-lg border border-line">
        <div className="flex items-center justify-between border-b border-line p-2"><Choice label="Language" options={[["Python", "Python"], ["JavaScript", "JavaScript"], ["curl", "curl"]] as const} value={language} onChange={setLanguage} /><CopyButton text={code} /></div>
        <pre className="overflow-x-auto p-5"><code dangerouslySetInnerHTML={{ __html: html }} /></pre>
      </div>
      <Section title="Calls">
        <table className="table"><tbody>{CALLS.map(([method, path, does]) => <tr key={method + path}><td className="w-16"><code className="text-soft">{method}</code></td><td><code className="font-medium">{path}</code></td><td className="text-soft">{does}</td></tr>)}</tbody></table>
        <a className="mt-3 inline-block underline underline-offset-4" href={`${SERVER}/docs`}>All calls</a>
      </Section>
    </>
  );
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  useEffect(() => { if (done) { const timer = setTimeout(() => setDone(false), 1500); return () => clearTimeout(timer); } }, [done]);
  return <Button look="quiet" icon={done ? Check : Copy} onClick={() => navigator.clipboard.writeText(text).then(() => setDone(true), () => undefined)}>{done ? "Copied" : "Copy"}</Button>;
}
