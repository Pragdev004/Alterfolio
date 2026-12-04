import { CaretDown } from "@phosphor-icons/react";
import type { ReactNode } from "react";

import { TrustLine } from "../../app/TrustLine";
import { QuietPlain } from "../../shared/ui/plainMode";

/** One full-width section of the page: a serif headline, an optional lead, then the content. The headline carries the section; there is no label above it. */
export function Band({ id, tone = "plain", title, lead, children }: { id: string; tone?: "plain" | "ask" | "soft"; title: string; lead?: ReactNode; children: ReactNode }) {
  return (
    <section className={`chapter chapter-${tone}`} aria-labelledby={`${id}-bh`}>
      <header className="chapter-head">
        <h2 id={`${id}-bh`}>{title}</h2>
        {lead && <p className="chapter-lead">{lead}</p>}
      </header>
      <QuietPlain.Provider value>{children}</QuietPlain.Provider>
    </section>
  );
}

const TRUST = ["Local-first", "Masked PAN only", "Rates you can check", "Nothing to sell you"];

/** The four promises on one quiet line, then the educational line and the method notes. */
export function TrustBand() {
  return (
    <section className="chapter chapter-trust" aria-label="Why you can trust the numbers">
      <ul className="trust-row">{TRUST.map((t) => <li key={t}>{t}</li>)}</ul>
      <TrustLine />
    </section>
  );
}

const FAQ: [string, string][] = [
  ["Can I add investments I hold elsewhere?", "Yes. Upload a CAS statement under Statements & Privacy. Its password is used once and never saved, and only a masked PAN is kept."],
  ["Does logging a trade move any money?", "No. Alterfolio is a record. It never places an order and never touches a broker account."],
  ["Where do the numbers come from?", "From the trades and statements you add, worked out by plain, tested code. The Copilot only explains numbers that are already computed."],
  ["Where can I see the charge rates?", "On the Where charges go card. It says whether the rates are verified and on what date."],
  ["Is this financial advice?", "No. It is educational. It names no security to act on, sets no price target and predicts no return."],
];

export function FaqBand() {
  return (
    <Band id="faq" title="A few things you might ask.">
      <div className="faq">
        {FAQ.map(([q, a]) => (
          <details key={q}>
            <summary>{q}<CaretDown className="ins-caret" size={16} aria-hidden /></summary>
            <p>{a}</p>
          </details>
        ))}
      </div>
    </Band>
  );
}
