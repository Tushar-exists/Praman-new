import { Check, ChevronDown, ChevronRight, Copy, LoaderCircle, X } from "lucide-react";
import { type ButtonHTMLAttributes, type ReactNode, type SelectHTMLAttributes, useEffect, useId, useRef, useState } from "react";
import type { Loaded } from "../data";
import { ago, when } from "./text";

const LOOKS = {
  main: "bg-ink text-white shadow-lift hover:bg-[#2a2a2e] disabled:bg-ink/25",
  line: "border border-ink/12 bg-white shadow-lift hover:border-ink/25 hover:bg-wash disabled:text-ink/35 disabled:hover:border-ink/12 disabled:hover:bg-white",
  bare: "text-soft hover:bg-ink/5 hover:text-ink disabled:text-ink/30",
};
export function look(kind: keyof typeof LOOKS = "line", big = false): string {
  const size = big ? "h-12 rounded-[10px] px-6 text-[15px]" : "h-8 rounded-lg px-3 text-[13px]";
  return `inline-flex items-center justify-center gap-1.5 font-medium whitespace-nowrap transition-[background-color,border-color,color,scale] active:scale-[0.98] ${size} ${LOOKS[kind]}`;
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  kind?: keyof typeof LOOKS;
  big?: boolean;
  busy?: boolean;
};
export function Button({ kind, big, busy, disabled, className, children, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled || busy}
      className={`${look(kind, big)} ${className ?? ""}`}
      {...rest}
    >
      {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export const FIELD =
  "h-9 w-full rounded-lg border border-ink/12 bg-white px-3 text-sm shadow-lift placeholder:text-ink/40 hover:border-ink/25 disabled:bg-wash";

export function Select({ className, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className={`relative block ${className ?? ""}`}>
      <select {...rest} className={`${FIELD} appearance-none pr-9`} />
      <ChevronDown className="pointer-events-none absolute top-2.5 right-3 size-4 text-soft" aria-hidden />
    </span>
  );
}

/** One block of a page: a title, an action and its content on a white sheet. */
export function Panel(props: {
  title?: ReactNode;
  action?: ReactNode;
  flush?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`min-w-0 rounded-xl border border-ink/8 bg-white shadow-lift ${props.className ?? ""}`}>
      {props.title && (
        <div className="flex min-h-12 items-center justify-between gap-4 border-b border-ink/8 py-2 pr-2.5 pl-5">
          <h2 className="text-sm font-semibold !tracking-tight">{props.title}</h2>
          {props.action}
        </div>
      )}
      <div className={props.flush ? "" : "p-5"}>{props.children}</div>
    </section>
  );
}

export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex h-6 items-center gap-1.5 rounded-md bg-ink/5 px-2 text-xs font-medium whitespace-nowrap text-ink/75">
      {children}
    </span>
  );
}

/** How long ago, with the exact time for a pointer that rests on it. */
export const Ago = ({ at }: { at: number }) => (
  <time dateTime={new Date(at * 1000).toISOString()} title={when(at)}>
    {ago(at)}
  </time>
);

/** A line that opens to show more. */
export function Fold({ label, className, children }: { label: ReactNode; className?: string; children: ReactNode }) {
  return (
    <details className={`group/fold ${className ?? ""}`}>
      <summary className="flex w-fit items-center gap-1 [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 transition-transform group-open/fold:rotate-90" aria-hidden />
        {label}
      </summary>
      {children}
    </details>
  );
}

export function Label({ text, hint, children }: { text: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium">{text}</span>
      {children}
      {hint && <span className="mt-1.5 block text-[13px] text-soft">{hint}</span>}
    </label>
  );
}

export function Alarm({ children }: { children: ReactNode }) {
  return (
    children && (
      <p role="alert" className="text-sm text-alarm">
        {children}
      </p>
    )
  );
}

export function Switch(props: {
  on: boolean;
  set: (on: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={props.on}
      aria-label={props.label}
      disabled={props.disabled}
      onClick={() => props.set(!props.on)}
      className="relative h-5 w-[34px] shrink-0 rounded-full bg-ink/20 transition-colors aria-checked:bg-ink disabled:opacity-35"
    >
      <span
        className={`absolute top-0.5 left-0.5 size-4 rounded-full bg-white shadow-sm transition-transform duration-200 ease-out ${props.on ? "translate-x-3.5" : ""}`}
      />
    </button>
  );
}

export function Tabs<T extends string>(props: {
  names: readonly T[];
  chosen: T;
  choose: (name: T) => void;
  label: string;
  children: ReactNode;
}) {
  const id = useId();
  const list = useRef<HTMLDivElement>(null);
  function move(step: number) {
    const next = (props.names.indexOf(props.chosen) + step + props.names.length) % props.names.length;
    props.choose(props.names[next]);
    (list.current?.children[next] as HTMLElement).focus();
  }
  return (
    <div>
      <div
        ref={list}
        role="tablist"
        aria-label={props.label}
        className="flex gap-6 border-b border-line"
        onKeyDown={(event) => {
          if (event.key === "ArrowRight") move(1);
          if (event.key === "ArrowLeft") move(-1);
        }}
      >
        {props.names.map((name) => (
          <button
            key={name}
            type="button"
            role="tab"
            id={`${id}-${name}`}
            aria-selected={name === props.chosen}
            aria-controls={`${id}-panel`}
            tabIndex={name === props.chosen ? 0 : -1}
            onClick={() => props.choose(name)}
            className="-mb-px border-b-2 border-transparent py-2.5 text-sm font-medium text-soft transition-colors hover:text-ink aria-selected:border-ink aria-selected:text-ink"
          >
            {name}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${props.chosen}`} className="pt-5">
        {props.children}
      </div>
    </div>
  );
}

export function CopyButton({ text, label = "Copy", dark }: { text: string; label?: string; dark?: boolean }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1600);
    return () => clearTimeout(timer);
  }, [copied]);
  return (
    <Button
      kind={dark ? "bare" : "line"}
      className={dark ? "!text-white/80 hover:!bg-white/10 hover:!text-white" : ""}
      onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}
    >
      {copied ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
      <span aria-live="polite">{copied ? "Copied" : label}</span>
    </Button>
  );
}

/** Copies the whole text. A secret in it is hidden on the screen, so nobody reads it over a shoulder. */
export function Code(props: { text: string; title?: string; wrap?: boolean; secret?: string; action?: ReactNode }) {
  const { text, title, wrap, secret, action } = props;
  return (
    <figure className="overflow-hidden rounded-xl bg-ink text-white shadow-sheet">
      <figcaption className="flex items-center justify-between gap-3 border-b border-white/10 py-1.5 pr-1.5 pl-4">
        <span className="truncate text-[13px] text-white/60">{title}</span>
        <span className="flex shrink-0">
          {action}
          <CopyButton text={text} dark />
        </span>
      </figcaption>
      <pre
        tabIndex={0}
        className={`max-h-[26rem] overflow-auto p-4 font-mono text-[13px] leading-relaxed text-white/90 whitespace-pre-wrap ${wrap ? "" : "sm:whitespace-pre"}`}
      >
        {secret ? text.replaceAll(secret, `${secret.slice(0, 6)}••••••••`) : text}
      </pre>
    </figure>
  );
}

/** A pop-up. It uses the browser's own dialog, which keeps the focus inside and closes on Escape. */
const SIZES = { small: "sm:w-[28rem]", side: "side slide-in sm:w-[31rem]", film: "sm:w-[70rem]" };

export function Dialog(props: { title: string; close: () => void; size?: keyof typeof SIZES; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current!.showModal();
    // Otherwise the focus lands on the close button. Tab still goes there next.
    dialog.current!.focus();
  }, []);
  return (
    <dialog
      ref={dialog}
      tabIndex={-1}
      onClose={props.close}
      onClick={(event) => event.target === dialog.current && dialog.current.close()}
      aria-label={props.title}
      className={`w-full rounded-2xl border border-ink/10 bg-white text-ink shadow-float outline-none ${SIZES[props.size ?? "small"]}`}
    >
      <div className="p-6">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{props.title}</h2>
          <Button kind="bare" className="-mr-2 !px-2" aria-label="Close" onClick={() => dialog.current?.close()}>
            <X className="size-4" aria-hidden />
          </Button>
        </div>
        {props.children}
      </div>
    </dialog>
  );
}

/** Shows a page's three states: loading, an error with a way out, or the content. */
export function Ready<T>({ from, children }: { from: Loaded<T>; children: (data: T) => ReactNode }) {
  if (from.data !== undefined) return children(from.data);
  if (from.error) {
    return (
      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-line p-5">
        <Alarm>{from.error}</Alarm>
        <Button onClick={from.reload}>Try again</Button>
      </div>
    );
  }
  return (
    <div role="status" aria-label="Loading" className="waiting space-y-3">
      <div className="h-24 rounded-xl bg-ink/5" />
      <div className="h-10 rounded-xl bg-ink/5" />
      <div className="h-10 w-2/3 rounded-xl bg-ink/5" />
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="px-6 py-12 text-center">
      <p className="text-[15px] font-semibold tracking-tight">{title}</p>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-soft">{children}</p>
      {action && <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  );
}
