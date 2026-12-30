import { Check, CircleSlash, FileText, Minus, X, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Outcome } from "./api";
import { pieces } from "./quote";

export const OUTCOMES: Record<Outcome, { label: string; icon: LucideIcon; color: string; box: string }> = {
  right: { label: "Right", icon: Check, color: "text-good", box: "bg-good text-white" },
  refused: { label: "Rightly refused", icon: CircleSlash, color: "text-good", box: "bg-good/15 text-good" },
  missed: { label: "Didn't answer", icon: Minus, color: "text-soft", box: "bg-[#dcddd9] text-soft" },
  wrong: { label: "Wrong", icon: X, color: "text-bad", box: "bg-bad text-white" },
};

export const Badge = ({ outcome }: { outcome: Outcome }) => {
  const { label, icon: Icon, color } = OUTCOMES[outcome];
  return <span className={`flex shrink-0 items-center gap-1.5 font-medium whitespace-nowrap ${color}`}><Icon size={16} />{label}</span>;
};

export const Proof = ({ text, quote }: { text: string; quote: [number, number] | null }) => (
  <>{pieces(text, quote).map(({ text: part, mark }, i) => (mark === "answer" ? <mark key={i} className="proof box-decoration-clone px-0.5 py-0.5 font-semibold text-ink">{part}</mark> : <span key={i} className={mark ? "text-ink" : ""}>{part}</span>))}</>
);

interface Props {
  question: ReactNode;
  answer: ReactNode;
  source: string | null;
  text: string;
  quote: [number, number] | null;
  badge?: ReactNode;
  aside?: ReactNode;
}

/** A question, its answer, and the words in the document that prove it. */
export const Receipt = ({ question, answer, source, text, quote, badge, aside }: Props) => (
  <article className="overflow-hidden rounded-lg border border-line">
    <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-4"><h3 className="text-base leading-6 text-soft">{question}</h3>{badge}</header>
    <div className="grid animate-step md:grid-cols-[2fr_3fr]">
      <div className="p-6"><p className="text-[28px] leading-9 font-semibold tracking-[-0.01em] break-words">{answer}</p>{aside && <div className="mt-3 text-soft">{aside}</div>}</div>
      <figure className="border-line bg-wash p-6 max-md:border-t md:border-l">
        <figcaption className="mb-3 flex items-center gap-2 text-[13px] text-soft"><FileText size={15} />{source ?? "No passage found"}</figcaption>
        <blockquote className="max-h-72 overflow-y-auto text-[15px] leading-7 whitespace-pre-line text-soft"><Proof text={text} quote={quote} /></blockquote>
      </figure>
    </div>
  </article>
);
