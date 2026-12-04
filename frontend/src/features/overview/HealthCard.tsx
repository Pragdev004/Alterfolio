import { ArrowUpRight, HeartStraight } from "@phosphor-icons/react";
import { Link } from "react-router-dom";

import { benchmarkDisplay } from "../../app/TrustPills";
import { useCas, useCharges, useFundamentalsAudit } from "../../shared/api/queries";
import { BentoCard, Pill, type Cols } from "../../shared/ui/bento";
import { TermHint } from "../../shared/ui/TermHint";

/** One tick per checklist result: mint passed, amber flagged, hatched unavailable. Counts are the server's; no composite score is made up. */
export function Ticks({ passed, flagged, unavailable }: { passed: number; flagged: number; unavailable: number }) {
  const ticks = [...Array<string>(passed).fill("ok"), ...Array<string>(flagged).fill("flag"), ...Array<string>(unavailable).fill("off")];
  return (
    <div className="ticks" role="img" aria-label={`${passed} passed, ${flagged} flagged, ${unavailable} unavailable`}>
      {ticks.map((t, i) => <span key={i} className={`tick ${t}`} style={{ "--i": i } as React.CSSProperties} />)}
    </div>
  );
}

/** Bottom-right card: how much of the ledger the checks could cover, and the state of each thing the audit leans on. */
export function HealthCard({ cols = 4 }: { cols?: Cols }) {
  const audit = useFundamentalsAudit();
  const charges = useCharges();
  const cas = useCas();
  const holdings = audit.data?.holdings ?? [];
  const sum = (k: "passed" | "flagged" | "unavailable") => holdings.reduce((n, h) => n + h.summary[k], 0);
  const gsec = benchmarkDisplay(audit.data);
  const snap = cas.data?.snapshot;
  return (
    <BentoCard id="health" title="Audit readiness" icon={<HeartStraight size={18} aria-hidden />} cols={cols}
      plain="A quick read on how complete the data behind your checks is."
      action={<Link className="card-link" to="/holdings">View full audit <ArrowUpRight size={12} aria-hidden /></Link>}>
      {holdings.length > 0 ? (
        <>
          <Ticks passed={sum("passed")} flagged={sum("flagged")} unavailable={sum("unavailable")} />
          <div className="badges">
            <Pill tone="ok">{sum("passed")} passed</Pill>
            <Pill tone="flag">{sum("flagged")} flagged</Pill>
            <Pill tone="muted">{sum("unavailable")} unavailable</Pill>
          </div>
        </>
      ) : (
        <p className="bento-note">{audit.data?.empty_text ?? "The checklist has not loaded yet."}</p>
      )}
      <ul className="rows" aria-label="What the audit relies on">
        <li><span className="rk">Charge rates</span>
          <span className="rv">{charges.data?.confidence === "VERIFIED_RATES" ? <Pill tone="ok">Verified {charges.data.rates_verified_on}</Pill> : charges.data?.confidence === "UNVERIFIED_RATES" ? <Pill tone="flag">Not verified</Pill> : <Pill tone="muted">No rates file</Pill>}</span></li>
        <li><span className="rk"><TermHint term="gsec">10Y G-Sec benchmark</TermHint></span>
          <span className="rv">{gsec ?? audit.data?.benchmark_text ?? <span className="na">Unavailable</span>}</span></li>
        <li><span className="rk"><TermHint term="corporate">Corporate actions</TermHint></span>
          <span className="rv"><span className="na">Unavailable</span> <span className="reason">The API does not list applied splits or bonuses.</span></span></li>
        <li><span className="rk"><TermHint term="cas">CAS reconciliation</TermHint></span>
          <span className="rv">{snap ? <>{snap.not_in_ledger_display} not in your ledger</> : (cas.data?.empty_text ?? <span className="na">Unavailable</span>)}</span></li>
      </ul>
    </BentoCard>
  );
}
