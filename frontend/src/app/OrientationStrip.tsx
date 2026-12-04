import { CaretDown, CaretUp, Receipt, Scales, SealCheck } from "@phosphor-icons/react";

import { useOrientationOpen } from "./preferences";

const POINTS = [
  { icon: Receipt, title: "True net-of-charges ledger", body: "Your profit and loss after statutory charges (STT, stamp duty, exchange fees, GST, DP charges) and after corporate actions such as splits and bonuses." },
  { icon: Scales, title: "Behavioural and skill audit", body: "Separates stock-picking skill from luck, and puts a price on the habits that cost you: holding losers, selling winners early, overtrading." },
  { icon: SealCheck, title: "Graham-Buffett and CAS checks", body: "Tests holdings against value and quality rules and a 10-year G-Sec yield, then reconciles your CDSL or NSDL statement. It never gives price targets or trading tips." },
] as const;

/** Says what the product does on first open. Collapses to one line; the choice is remembered in this browser. */
export function OrientationStrip() {
  const [open, setOpen] = useOrientationOpen();
  return (
    <section className={open ? "orient" : "orient closed"} aria-label="What Alterfolio does">
      <div className="orient-top">
        <p className="orient-title">Portfolio Forensic &amp; Audit Engine</p>
        <button type="button" className="orient-toggle" aria-expanded={open} aria-controls="orient-body" onClick={() => setOpen(!open)}>
          {open ? <CaretUp size={14} aria-hidden /> : <CaretDown size={14} aria-hidden />}
          <span>{open ? "Hide" : "What does Alterfolio do?"}</span>
        </button>
      </div>
      {open && (
        <ul id="orient-body" className="orient-list">
          {POINTS.map(({ icon: Ico, title, body }, i) => (
            <li key={title}>
              <span className="orient-ico"><Ico size={20} aria-hidden /></span>
              <div><p className="orient-h"><span className="orient-n">{i + 1}</span> {title}</p><p className="orient-p">{body}</p></div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
