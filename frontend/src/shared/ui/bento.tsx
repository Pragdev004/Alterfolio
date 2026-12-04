import { CheckCircle, Info, MinusCircle, WarningCircle } from "@phosphor-icons/react";
import type { ReactNode } from "react";

import { TermsOff, useQuietPlain } from "./plainMode";

/** Status pill. Meaning is never carried by colour alone: every tone has its own icon and the words. ok = verified, flag = needs a look,
 * info = neutral fact, muted = unavailable or not applicable. Pass `icon={false}` to leave the icon out where a larger one is already beside it. */
export type Cols = 4 | 5 | 6 | 7 | 8 | 12;
export type Tone = "ok" | "flag" | "info" | "muted";

const TONE_ICON = {
  ok: <CheckCircle size={14} weight="fill" aria-hidden />,
  flag: <WarningCircle size={14} weight="fill" aria-hidden />,
  info: <Info size={14} weight="fill" aria-hidden />,
  muted: <MinusCircle size={14} weight="fill" aria-hidden />,
} as const;

export function Pill({ tone = "info", icon, children, title }: { tone?: Tone; icon?: ReactNode | false; children: ReactNode; title?: string }) {
  return (
    <span className={`pill pill-${tone}`} title={title}>
      {icon === false ? null : (icon ?? TONE_ICON[tone])}
      <span>{children}</span>
    </span>
  );
}

/** One bento tile. `cols` is the desktop span out of 12; tablet and phone spans come from the grid, not from the tile.
 * `plain` is the one-line everyday-language reading of what the card shows. */
export function BentoCard({
  id, title, icon, action, plain, cols = 4, className = "", children,
}: { id: string; title: string; icon?: ReactNode; action?: ReactNode; plain?: ReactNode; cols?: Cols; className?: string; children: ReactNode }) {
  const quiet = useQuietPlain();
  return (
    <section id={id} className={`bento-card span-${cols} ${className}`.trim()} aria-labelledby={`${id}-h`}>
      <header className="bento-head">
        <h2 id={`${id}-h`}>{icon}<span>{title}</span></h2>
        {action}
      </header>
      {plain && <p className={quiet ? "plain plain-quiet" : "plain"}><TermsOff.Provider value={quiet}>{plain}</TermsOff.Provider></p>}
      {children}
    </section>
  );
}

/** A calm "not available" state: the word, the server's plain reason, an optional everyday explanation, and the next step when there is one. */
export function Unavail({ reason, why, action }: { reason?: string | null; why?: ReactNode; action?: ReactNode }) {
  return (
    <div className="unavail">
      <span className="na">Unavailable</span>
      {reason ? <span className="reason unavail-why">{reason}</span> : null}
      {why ? <span className="unavail-why">{why}</span> : null}
      {action ? <span className="unavail-next">{action}</span> : null}
    </div>
  );
}

/** A figure with its label: the server's display string, or a friendly Unavailable with the server's reason. */
export function Stat({ label, display, unavailable, reason, next, big = false }: { label: ReactNode; display: string; unavailable: boolean; reason?: string | null; next?: ReactNode; big?: boolean }) {
  return (
    <div className="stat">
      <dt>{label}</dt>
      <dd>
        {unavailable ? <Unavail reason={reason} action={next} /> : <span key={display} className={big ? "stat-fig big fade-key" : "stat-fig fade-key"}>{display}</span>}
      </dd>
    </div>
  );
}
