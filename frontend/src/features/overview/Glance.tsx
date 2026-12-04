import { Check, CheckCircle, Circle, MinusCircle, WarningCircle } from "@phosphor-icons/react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useBiases, useCharges, useFundamentalsAudit, useImportStatus, useTrips } from "../../shared/api/queries";
import type { ChargeTotals } from "../../shared/api/types";
import { BentoCard, Unavail } from "../../shared/ui/bento";
import { shares, signedFractions, timeline } from "../../shared/ui/geometry";
import { ReturnsHistogram } from "../trips/TripCharts";
import { CIRC, parts, R } from "./ChargesCard";
import { Ticks } from "./HealthCard";
import { useSetupSteps } from "./useSetupSteps";

const HABITS: Record<string, string> = { DISPOSITION: "Disposition", CHASING: "Chasing", OVERTRADING: "Overtrading" };
const open = (to: string, hash: string, label: string) => <Link className="card-link" to={{ pathname: to, hash }} aria-label={`Open ${label}`}>Open</Link>;

/** Where you are in setting up the ledger: three steps on a line, filled when done. The steps come from the same API state as the checklist. */
function SetupPath() {
  const steps = useSetupSteps();
  // A node pops only when its step turns done while this card is on screen, never on the first paint of a step that was already done.
  const [seen, setSeen] = useState<boolean[] | null>(null);
  const [turned, setTurned] = useState<boolean[]>([]);
  if (steps && (!seen || steps.some((ok, i) => ok !== seen[i]))) {
    setTurned(seen ? steps.map((ok, i) => ok && !seen[i]) : []);
    setSeen(steps);
  }
  if (!steps) return <p className="bento-note">Reading your ledger</p>;
  const labels = ["Trades", "History", "Statement"];
  const done = steps.filter(Boolean).length;
  return (
    <>
      <ol className="stepper" aria-label={`${done} of ${steps.length} set up`}>
        {steps.map((ok, i) => (
          <li key={labels[i]} className={ok ? "done" : "todo"}>
            <span className={turned[i] ? "node just" : "node"}>{ok ? <Check size={16} weight="bold" aria-hidden /> : <Circle size={16} aria-hidden />}</span>
            <span>{labels[i]}</span>
            <span className="vh">{ok ? "done" : "to do"}</span>
          </li>
        ))}
      </ol>
      <p className="glance-big">{done} of {steps.length} <span>set up</span></p>
    </>
  );
}

/** Covered ranges and gaps on one line of dates, read-only; the full interactive line is further down. */
function HistoryMini() {
  const q = useImportStatus();
  const s = q.data;
  if (!s) return <p className="bento-note">{q.isError ? "Unavailable" : "Reading your uploads"}</p>;
  const cover = (s.coverage ?? []).map((c) => ({ kind: "cover" as const, from: c.from_date, to: c.to_date }));
  const gaps = (s.gaps ?? []).map((g) => ({ kind: "gap" as const, from: g.from_date, to: g.to_date }));
  const all = [...cover, ...gaps];
  if (all.length === 0) return <Unavail reason="No tradebook uploaded yet." action={<Link className="card-link" to="/upload">Upload one</Link>} />;
  const first = [...(s.coverage ?? []), ...(s.gaps ?? [])].reduce((a, b) => (a.from_date <= b.from_date ? a : b)).from_display;
  const last = [...(s.coverage ?? []), ...(s.gaps ?? [])].reduce((a, b) => (a.to_date >= b.to_date ? a : b)).to_display;
  return (
    <>
      <div className="mini-line" role="img" aria-label={`${s.batches.length} uploads, ${gaps.length} missing ranges, ${first} to ${last}`}>
        {timeline(all).map(({ item, left, width }) => <span key={`${item.kind}-${item.from}`} className={`mini-seg ${item.kind}`} style={{ left: `${left}%`, width: `${width}%` }} />)}
      </div>
      <div className="hs-axis" aria-hidden="true"><span>{first}</span><span>{last}</span></div>
      <p className="glance-legend">
        <span><i className="sw cover" aria-hidden="true" />{s.batches.length} {s.batches.length === 1 ? "upload" : "uploads"}</span>
        <span><i className="sw gap" aria-hidden="true" />{gaps.length} {gaps.length === 1 ? "gap" : "gaps"}</span>
        {s.rejected_rows_total > 0 && <span><WarningCircle size={14} weight="fill" aria-hidden />{s.rejected_rows_total} rejected {s.rejected_rows_total === 1 ? "row" : "rows"}</span>}
      </p>
    </>
  );
}

/** The seven charge parts as a small ring with the three largest named. Slice length is geometry from each value; every label is the server's. */
function ChargeMix({ t }: { t: ChargeTotals }) {
  const items = parts(t);
  const frac = shares(items.map((i) => i.value));
  const lengths = frac.map((f) => f * CIRC);
  const starts = lengths.map((_, i) => lengths.slice(0, i).reduce((a, b) => a + b, 0));
  const top = items.map((it, i) => ({ it, i, f: frac[i] ?? 0 })).filter((x) => x.f > 0).sort((a, b) => b.f - a.f).slice(0, 3);
  return (
    <div className="mix">
      <div className="donut mini-donut" role="img" aria-label={`Charge mix, total ${t.total_display}`}>
        <svg viewBox="0 0 180 180" aria-hidden="true">
          <circle cx="90" cy="90" r={R} stroke="var(--paper-2)" />
          {items.map((it, i) => {
            const len = Math.max((lengths[i] ?? 0) - 2, 0);
            return <circle key={it.key} className="seg" cx="90" cy="90" r={R} stroke={`var(--c${i + 1})`} strokeDasharray={`${len} ${CIRC - len}`} strokeDashoffset={-(starts[i] ?? 0)} />;
          })}
        </svg>
        <div className="donut-center" aria-hidden="true"><span className="k">Total</span><span className="v">{t.total_display}</span></div>
      </div>
      <ul className="mix-top" aria-label="Largest charge parts">
        {top.map(({ it, i }) => <li key={it.key}><span className="dot" style={{ background: `var(--c${i + 1})` }} aria-hidden="true" /><span>{it.label}</span><strong>{it.display}</strong></li>)}
      </ul>
    </div>
  );
}

function Charges() {
  const q = useCharges();
  const c = q.data;
  if (!c) return <p className="bento-note">{q.isError ? "Unavailable" : "Estimating charges"}</p>;
  if (!c.totals || c.status === "UNAVAILABLE") return <Unavail reason={c.status_text} />;
  return <ChargeMix t={c.totals} />;
}

/** Every check result as a tick, with the three counts the server sent. */
function Checks() {
  const q = useFundamentalsAudit();
  const holdings = q.data?.holdings ?? [];
  if (!q.data) return <p className="bento-note">{q.isError ? "Unavailable" : "Reading the checks"}</p>;
  if (holdings.length === 0) return <Unavail reason={q.data.empty_text || "No statements have been added yet."} action={<Link className="card-link" to="/sources">Add statements</Link>} />;
  const sum = (k: "passed" | "flagged" | "unavailable") => holdings.reduce((n, h) => n + h.summary[k], 0);
  return (
    <>
      <Ticks passed={sum("passed")} flagged={sum("flagged")} unavailable={sum("unavailable")} />
      <p className="glance-legend">
        <span><CheckCircle size={14} weight="fill" aria-hidden />{sum("passed")} passed</span>
        <span><WarningCircle size={14} weight="fill" aria-hidden />{sum("flagged")} flagged</span>
        <span><MinusCircle size={14} weight="fill" aria-hidden />{sum("unavailable")} unavailable</span>
      </p>
    </>
  );
}

/** What each habit has cost, as bars. Length is geometry from the value; the figure beside it is the server's display. */
function Habits() {
  const q = useBiases(null);
  const rows = q.data?.biases ?? [];
  if (!q.data) return <p className="bento-note">{q.isError ? "Unavailable" : "Reading your habits"}</p>;
  const fr = signedFractions(rows.map((b) => b.cost_inr.value));
  return (
    <ul className="hbars" aria-label="Cost of each habit">
      {rows.map((b, i) => {
        const f = fr[i] ?? null;
        return (
          <li key={b.kind}>
            <span className="hb-name">{HABITS[b.kind] ?? b.kind}</span>
            <span className="hb-track" aria-hidden="true"><span className={f === null ? "hb-bar none" : "hb-bar"} style={{ width: f === null ? "14%" : `${Math.max(Math.abs(f) * 100, 3)}%` }} /></span>
            <strong className="hb-val">{f === null ? "n/a" : b.cost_inr.display}</strong>
          </li>
        );
      })}
    </ul>
  );
}

/** How every closed trip ended, as one histogram; the detail and the worst trips are on Holdings & Habits. */
function TripReturns() {
  const q = useTrips(null);
  if (!q.data) return <p className="bento-note">{q.isError ? "Unavailable" : "Reading your trips"}</p>;
  if (q.data.trips.length === 0) return <Unavail reason="No position has been fully sold yet." />;
  return <ReturnsHistogram trips={q.data.trips} bins={20} />;
}

/** The whole ledger in a few small pictures. Each one opens its detail. No sentence is needed to read it. */
export function Glance() {
  return (
    <div className="bento glance" aria-label="At a glance">
      <BentoCard id="g-setup" title="Set-up" cols={4} action={open("/overview", "next", "set-up")}><SetupPath /></BentoCard>
      <BentoCard id="g-history" title="History" cols={8} action={open("/overview", "coverage", "history")}><HistoryMini /></BentoCard>
      <BentoCard id="g-trips" title="How trips ended" cols={8} action={open("/holdings", "trouble", "trips")}><TripReturns /></BentoCard>
      <BentoCard id="g-charges" title="Charge mix" cols={4} action={open("/overview", "charges", "charges")}><Charges /></BentoCard>
      <BentoCard id="g-checks" title="Checks" cols={6} action={open("/holdings", "h-checklist", "checks")}><Checks /></BentoCard>
      <BentoCard id="g-habits" title="Habit costs" cols={6} action={open("/holdings", "bias", "habit costs")}><Habits /></BentoCard>
    </div>
  );
}
