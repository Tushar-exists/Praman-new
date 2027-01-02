import type { About } from "../api";
import { useData } from "../data";

/** What people need to know before they depend on Praman. The numbers come from this server. */
export function Questions() {
  const { data } = useData<About>("", "/about");
  if (!data) return null;
  const all: [question: string, answer: string][] = [
    [
      "Can it still be wrong?",
      "Yes. The marked words show where an answer comes from, so you can check it. They don't guarantee that it is the right one. That's why every project can have its own test, and a limit on wrong answers.",
    ],
    [
      "Is it better than a language model with my files?",
      "No. On 943 questions, plain RAG with Claude Haiku 5.5, told to stay silent when in doubt, gave 392 right and 93 wrong answers. Praman gave 320 right and 87 wrong. Praman is for when you can't or don't want to use a language model: it runs on a normal computer, sends nothing away and costs nothing for each question.",
    ],
    [
      "Where are my documents?",
      data.public
        ? `On this server's disk, and they survive a restart. It is a shared public server, so don't upload private documents. Projects that nobody uses for ${data.keep_days} days are deleted.`
        : "On the disk of the computer that runs Praman, and they survive a restart. Nothing is sent anywhere.",
    ],
    [
      "I lost my key, or it leaked",
      "If it leaked, rotate it in the dashboard: you get a new key, and the old one stops working at once. A lost key can't be recovered, because the server keeps only a fingerprint of it.",
    ],
    [
      "How do I delete everything?",
      "Delete the project in the dashboard. Its documents, tests, history and key are gone for good.",
    ],
    [
      "What are the limits?",
      `Each key holds up to ${data.files} files and ${data.passages.toLocaleString("en")} passages, about ${Math.round((data.passages * 95) / 400 / 10) * 10} pages. PDF, Word, text and Markdown work. A scanned PDF without text doesn't.`,
    ],
    [
      "How fast is it?",
      "On a laptop without a GPU, most answers take 3 to 8 seconds. Turning off reranking or second look makes them faster, and your test shows what that costs in right answers.",
    ],
  ];
  return (
    <div className="divide-y divide-line border-y border-line">
      {all.map(([question, answer]) => (
        <details key={question} className="group">
          <summary className="flex items-center justify-between gap-4 py-4 font-medium [&::-webkit-details-marker]:hidden">
            {question}
            <span aria-hidden className="text-xl font-light text-soft transition-transform group-open:rotate-45">
              +
            </span>
          </summary>
          <p className="max-w-prose pb-5 text-[15px] text-soft">{answer}</p>
        </details>
      ))}
    </div>
  );
}
