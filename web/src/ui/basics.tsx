import { Check, Copy, LoaderCircle } from "lucide-react";
import { type ButtonHTMLAttributes, type ReactNode, useEffect, useId, useRef, useState } from "react";
import type { Loaded } from "../data";

const LOOKS = {
  main: "bg-ink text-white hover:bg-ink/85 disabled:bg-ink/25",
  line: "border border-line bg-white hover:border-ink/40 disabled:text-ink/35 disabled:hover:border-line",
  bare: "text-soft hover:text-ink disabled:text-ink/30",
};
export function look(kind: keyof typeof LOOKS = "line", big = false): string {
  const size = big ? "h-12 px-6 text-[15px]" : kind === "bare" ? "h-9 px-1.5" : "h-9 px-3.5";
  return `inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium whitespace-nowrap transition-colors ${size} ${LOOKS[kind]}`;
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
  "w-full rounded-lg border border-line bg-white px-3 py-2 text-sm placeholder:text-ink/40 hover:border-ink/30";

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
      className="relative h-6 w-10 shrink-0 rounded-full bg-ink/20 transition-colors aria-checked:bg-ink disabled:opacity-35"
    >
      <span
        className={`absolute top-0.5 left-0.5 size-5 rounded-full bg-white shadow-sm transition-transform ${props.on ? "translate-x-4" : ""}`}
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

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1600);
    return () => clearTimeout(timer);
  }, [copied]);
  return (
    <Button onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}>
      {copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      <span aria-live="polite">{copied ? "Copied" : label}</span>
    </Button>
  );
}

export function Code({ text, title, wrap }: { text: string; title?: string; wrap?: boolean }) {
  return (
    <figure className="overflow-hidden rounded-xl border border-line">
      <figcaption className="flex items-center justify-between gap-3 border-b border-line bg-wash py-1.5 pr-1.5 pl-4">
        <span className="truncate text-[13px] text-soft">{title}</span>
        <CopyButton text={text} />
      </figcaption>
      <pre
        tabIndex={0}
        className={`max-h-[26rem] overflow-auto p-4 font-mono text-[13px] leading-relaxed whitespace-pre-wrap ${wrap ? "" : "sm:whitespace-pre"}`}
      >
        {text}
      </pre>
    </figure>
  );
}

/** A pop-up. It uses the browser's own dialog, which keeps the focus inside and closes on Escape. */
const SIZES = { small: "sm:w-[30rem]", wide: "sm:w-[42rem]", film: "sm:w-[70rem]" };

export function Dialog(props: { title: string; close: () => void; size?: keyof typeof SIZES; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      onClose={props.close}
      onClick={(event) => event.target === dialog.current && dialog.current.close()}
      aria-label={props.title}
      className={`w-full rounded-2xl border border-line bg-white shadow-2xl ${SIZES[props.size ?? "small"]}`}
    >
      <div className="enter p-6">
        <h2 className="mb-5 text-xl font-semibold">{props.title}</h2>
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
    <div className="rounded-xl border border-dashed border-ink/20 px-6 py-12 text-center">
      <p className="font-medium">{title}</p>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-soft">{children}</p>
      {action && <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  );
}
