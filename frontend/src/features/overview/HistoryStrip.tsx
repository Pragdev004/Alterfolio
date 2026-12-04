import { CalendarX, CheckCircle, WarningCircle } from "@phosphor-icons/react";
import { useState } from "react";
import { Link } from "react-router-dom";

import type { ImportStatus } from "../../shared/api/types";
import { timeline } from "../../shared/ui/geometry";

interface Range { key: string; kind: "cover" | "gap"; from: string; to: string; label: string; text: string | null }

/** Your trade history on one line of dates. Covered ranges are solid, missing ranges are hatched, and each is a button: select one to read what
 * it means and what to upload. Replaces the stacked warning bars. Positions come from the ISO dates; every word about a range is the server's. */
export function HistoryStrip({ status }: { status: ImportStatus }) {
  const [picked, setPicked] = useState<string | null>(null);
  const [showRejected, setShowRejected] = useState(false);
  const covered: Range[] = (status.coverage ?? []).map((c) => ({ key: `c-${c.from_date}`, kind: "cover", from: c.from_date, to: c.to_date, label: `${c.from_display} to ${c.to_display}`, text: null }));
  const gaps: Range[] = (status.gaps ?? []).map((g) => ({ key: `g-${g.from_date}`, kind: "gap", from: g.from_date, to: g.to_date, label: `${g.from_display} to ${g.to_display}`, text: g.text ?? null }));
  const all = [...covered, ...gaps];
  if (all.length === 0) return null;
  const firstDisplay = [...(status.coverage ?? []), ...(status.gaps ?? [])].reduce((a, b) => (a.from_date <= b.from_date ? a : b)).from_display;
  const lastDisplay = [...(status.coverage ?? []), ...(status.gaps ?? [])].reduce((a, b) => (a.to_date >= b.to_date ? a : b)).to_display;
  const on = all.find((r) => r.key === picked) ?? null;
  const rejected = status.rejected_rows_total;
  return (
    <div className="hs">
      <div className="hs-track" role="group" aria-label={`Covered and missing date ranges from ${firstDisplay} to ${lastDisplay}. Select a range for details.`}>
        {timeline(all).map(({ item, left, width }) => (
          <button key={item.key} type="button" className={`hs-seg ${item.kind}${picked === item.key ? " on" : ""}`} style={{ left: `${left}%`, width: `${width}%` }}
            aria-pressed={picked === item.key} aria-label={`${item.kind === "gap" ? "Missing" : "Covered"}: ${item.label}`}
            onClick={() => setPicked(picked === item.key ? null : item.key)} />
        ))}
      </div>
      <div className="hs-axis" aria-hidden="true"><span>{firstDisplay}</span><span>{lastDisplay}</span></div>
      <div className="hs-detail" aria-live="polite">
        {!on && <p>Select a range on the line to see what it means.</p>}
        {on?.kind === "cover" && <p><CheckCircle size={16} weight="fill" aria-hidden /> <strong>Covered: {on.label}.</strong> Trades in this range are recorded.</p>}
        {on?.kind === "gap" && (
          <>
            <p><CalendarX size={16} weight="fill" aria-hidden /> <strong>Missing: {(on.text ?? on.label).replace(/\.$/, "")}.</strong> Trades in this range are not in your ledger, so figures that depend on them may be incomplete.</p>
            <Link className="cta cta-sm" to="/upload">Upload this range</Link>
          </>
        )}
      </div>
      {rejected > 0 && (
        <div className="hs-reject">
          <button type="button" aria-expanded={showRejected} onClick={() => setShowRejected((v) => !v)}>
            <WarningCircle size={16} weight="fill" aria-hidden />{rejected} rejected {rejected === 1 ? "row" : "rows"}: what that means
          </button>
          {showRejected && (
            <p>{status.warning ?? "Some rows in your uploads were rejected."} Figures that depend on them may be off. <Link to={{ pathname: "/upload", hash: "previous" }}>See the upload results</Link></p>
          )}
        </div>
      )}
    </div>
  );
}
