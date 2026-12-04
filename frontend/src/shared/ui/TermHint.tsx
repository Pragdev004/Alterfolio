import { Question } from "@phosphor-icons/react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { GLOSSARY, type GlossaryTerm } from "../glossary";
import { useTermsOff } from "./plainMode";

/** A finance term with a small `?` that opens a plain-English explanation. Works by click, Enter or Space (so on touch screens too), closes with
 * Escape or a click elsewhere, and the explanation is announced as a note tied to the button. */
export function TermHint({ term, children }: { term: GlossaryTerm; children?: ReactNode }) {
  const entry = GLOSSARY[term];
  const off = useTermsOff();
  const [open, setOpen] = useState(false);
  const id = useId();
  const root = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setOpen(false); (root.current?.querySelector("button") as HTMLElement | null)?.focus(); } };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc, true);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc, true); };
  }, [open]);
  if (off) return <>{children ?? entry.label}</>;
  return (
    <span className="term" ref={root}>
      <button type="button" className="term-btn" aria-expanded={open} aria-describedby={open ? id : undefined} onClick={() => setOpen((v) => !v)}>
        <span className="term-label">{children ?? entry.label}</span>
        <Question size={12} weight="bold" className="term-q" aria-hidden />
      </button>
      {open && (
        <span className="term-pop" role="note" id={id}>
          <strong>{entry.label}</strong>
          <span>{entry.text}</span>
        </span>
      )}
    </span>
  );
}
