import { CaretDown } from "@phosphor-icons/react";
import type { ReactNode } from "react";

import { Pill, type Tone } from "./bento";

/** One finding in plain words: a label, a status (icon and word, never colour alone), one sentence of meaning, and, when the server sent any,
 * the evidence behind it in a native details element (keyboard and screen reader support come with the element). Actions sit outside the
 * summary so a link is never nested inside a control. */
export function InsightRow({ icon, label, status, tone, meaning, evidence, action }: {
  icon: ReactNode; label: string; status: string; tone: Tone; meaning: ReactNode; evidence?: ReactNode; action?: ReactNode;
}) {
  const head = (
    <span className="ins-head">
      <span className="ins-label">{label}</span>
      <Pill tone={tone}>{status}</Pill>
      <span className="ins-meaning step-text">{meaning}</span>
    </span>
  );
  return (
    <li className="insight">
      <span className="step-ico" aria-hidden="true">{icon}</span>
      {evidence ? (
        <details className="ins-body">
          <summary>{head}<CaretDown className="ins-caret" size={14} aria-hidden /></summary>
          <div className="ins-evidence">{evidence}</div>
        </details>
      ) : <div className="ins-body">{head}</div>}
      {action && <span className="step-action">{action}</span>}
    </li>
  );
}
