import type { LucideIcon } from "lucide-react";
import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";

const BUTTON = "inline-flex h-9 items-center justify-center gap-2 rounded-md font-medium whitespace-nowrap transition-colors duration-100";
const LOOKS = {
  main: `${BUTTON} bg-ink text-white enabled:hover:bg-[#333733]`,
  plain: `${BUTTON} border border-line bg-white enabled:hover:bg-wash`,
  quiet: `${BUTTON} text-soft enabled:hover:bg-wash enabled:hover:text-ink`,
};
export type Look = keyof typeof LOOKS;
export const look = (name: Look = "plain") => `${LOOKS[name].replaceAll("enabled:", "")} px-3.5`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: Look;
  icon?: LucideIcon;
}
export const Button = ({ look: name = "plain", icon: Icon, children, className = "", ...rest }: ButtonProps) => (
  <button type="button" className={`${LOOKS[name]} ${children ? "px-3.5" : "w-9 shrink-0"} ${className}`} {...rest}>{Icon && <Icon size={16} />}{children}</button>
);

export const Section = ({ title, note, action, children }: { title: string; note?: ReactNode; action?: ReactNode; children: ReactNode }) => (
  <section className="mt-10 first:mt-0">
    <header className="mb-3 flex flex-wrap items-end justify-between gap-3">
      <div><h2 className="text-base font-semibold">{title}</h2>{note && <p className="max-w-[70ch] text-soft">{note}</p>}</div>{action}
    </header>
    {children}
  </section>
);

/** A row of choices where one is on. */
export function Choice<T extends string>({ label, options, value, onChange }: { label: string; options: readonly (readonly [T, ReactNode])[]; value: T; onChange: (value: T) => void }) {
  return (
    <div role="group" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-md bg-wash p-0.5">
      {options.map(([id, name]) => (
        <button key={id} type="button" aria-pressed={id === value} onClick={() => onChange(id)}
          className="h-8 rounded px-3 whitespace-nowrap text-soft transition-colors duration-100 hover:text-ink aria-pressed:bg-white aria-pressed:font-medium aria-pressed:text-ink aria-pressed:shadow-[0_0_0_1px_var(--color-line)]">{name}</button>
      ))}
    </div>
  );
}

export const Empty = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) => (
  <div className="flex flex-col items-center gap-1 rounded-lg border border-dashed border-line px-6 py-12 text-center"><Icon size={22} className="mb-2 text-soft" /><b className="font-semibold">{title}</b><div className="text-soft">{children}</div></div>
);

/** A marker stroke across a page. */
export const Mark = ({ className = "size-6" }: { className?: string }) => (
  <svg className={className} width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="5" fill="var(--color-ink)" /><path d="M5 8h14M5 17h7" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" /><path d="M5 12.5h14" stroke="var(--color-proof)" strokeWidth="4" /></svg>
);

export function Modal({ label, onClose, children }: { label: string; onClose: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!dialog.current?.open) dialog.current?.showModal(); }, []);
  return (
    <dialog ref={dialog} aria-label={label} onClose={onClose} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      className="w-[calc(100%-32px)] max-w-[440px] rounded-xl border border-line bg-white shadow-[0_24px_64px_rgb(24_26_24/0.18)]">{children}</dialog>
  );
}
