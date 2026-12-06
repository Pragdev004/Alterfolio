import { forwardRef, useImperativeHandle, useRef, useState, type ClipboardEvent, type ChangeEvent, type KeyboardEvent } from "react";

const LENGTH = 6;
const EMPTY = Array.from({ length: LENGTH }, () => "");

export interface OtpHandle {
  clear: () => void; // empty every field and put the cursor on the first
  focus: () => void;
}

interface Props {
  onChange: (code: string) => void;
  disabled?: boolean;
  invalid?: boolean;
  describedBy?: string;
}

/** Six single-digit fields that behave as one: digits move the cursor on, Backspace steps back, a pasted or auto-filled code
 * spreads across all of them. The parent only ever sees the joined digits; a gap means the code is not complete. */
export const OtpInput = forwardRef<OtpHandle, Props>(function OtpInput({ onChange, disabled, invalid, describedBy }, ref) {
  const [digits, setDigits] = useState<string[]>(EMPTY);
  const cells = useRef<(HTMLInputElement | null)[]>([]);
  const focusAt = (i: number) => cells.current[Math.max(0, Math.min(LENGTH - 1, i))]?.focus();

  const commit = (next: string[]) => {
    setDigits(next);
    onChange(next.join("")); // a gap leaves at most five digits, so a joined code of six is always complete
  };
  const setAt = (i: number, digit: string) => commit(digits.map((d, at) => (at === i ? digit : d)));
  const spread = (from: number, text: string) => {
    const start = text.length >= LENGTH ? 0 : from;
    const next = digits.slice();
    [...text].slice(0, LENGTH - start).forEach((ch, k) => { next[start + k] = ch; });
    commit(next);
    focusAt(start + Math.min(text.length, LENGTH - start));
  };

  useImperativeHandle(ref, () => ({
    clear: () => { commit(EMPTY); focusAt(0); },
    focus: () => focusAt(0),
  }));

  const typed = (i: number, e: ChangeEvent<HTMLInputElement>) => {
    const clean = e.target.value.replace(/\D/g, "");
    const own = digits[i] ?? "";
    if (clean === "") return setAt(i, "");
    if (clean.length === 2 && own) { // typed over a filled field without selecting it: keep the new digit
      const fresh = clean.replace(own, "");
      setAt(i, fresh.slice(0, 1) || own);
      return focusAt(i + 1);
    }
    if (clean.length === 1) {
      setAt(i, clean);
      return focusAt(i + 1);
    }
    spread(i, clean);
  };

  const keys = (i: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !digits[i] && i > 0) {
      e.preventDefault();
      setAt(i - 1, "");
      focusAt(i - 1);
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      focusAt(i - 1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      focusAt(i + 1);
    }
  };

  const pasted = (i: number, e: ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const clean = e.clipboardData.getData("text").replace(/\D/g, "");
    if (clean) spread(i, clean);
  };

  return (
    <div className="otp" role="group" aria-label="6-digit code">
      {digits.map((d, i) => (
        <input
          key={i}
          ref={(el) => { cells.current[i] = el; }}
          className="otp-cell"
          type="text"
          inputMode="numeric"
          autoComplete={i === 0 ? "one-time-code" : "off"}
          aria-label={`Digit ${i + 1} of ${LENGTH}`}
          aria-invalid={invalid ? true : undefined}
          aria-describedby={describedBy}
          value={d}
          disabled={disabled}
          onChange={(e) => typed(i, e)}
          onKeyDown={(e) => keys(i, e)}
          onPaste={(e) => pasted(i, e)}
          onFocus={(e) => e.currentTarget.select()}
        />
      ))}
    </div>
  );
});
