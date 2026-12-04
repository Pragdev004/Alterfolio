import { CalendarCheck } from "@phosphor-icons/react";
import { Link } from "react-router-dom";

import { useImportStatus } from "../../shared/api/queries";
import type { ImportStatus } from "../../shared/api/types";
import { AskAbout } from "../../shared/ui/AskAbout";
import { BentoCard, Pill, type Cols } from "../../shared/ui/bento";
import { timeline } from "../../shared/ui/geometry";
import { ErrorState, Skeleton } from "../../shared/ui/States";
import { HistoryStrip } from "./HistoryStrip";

/** Covered ranges and gaps drawn on one line of dates. Positions come from the ISO dates; every word is the server's. */
export function CoverageTimeline({ status }: { status: ImportStatus }) {
  const covered = (status.coverage ?? []).map((c) => ({ kind: "cover" as const, from: c.from_date, to: c.to_date, label: `${c.from_display} to ${c.to_display}` }));
  const gaps = (status.gaps ?? []).map((g) => ({ kind: "gap" as const, from: g.from_date, to: g.to_date, label: `${g.from_display} to ${g.to_display}` }));
  const all = [...covered, ...gaps];
  if (all.length === 0) return null;
  const first = all.reduce((a, b) => (a.from <= b.from ? a : b));
  const last = all.reduce((a, b) => (a.to >= b.to ? a : b));
  const lastDisplay = [...(status.coverage ?? []), ...(status.gaps ?? [])].find((r) => r.to_date === last.to)?.to_display;
  const firstDisplay = [...(status.coverage ?? []), ...(status.gaps ?? [])].find((r) => r.from_date === first.from)?.from_display;
  return (
    <figure style={{ margin: 0 }}>
      <div className="tl" role="img" aria-label={`Covered and missing date ranges from ${firstDisplay} to ${lastDisplay}`}>
        {timeline(all).map(({ item, left, width }) => (
          <span key={`${item.kind}-${item.from}`} className={`tl-seg ${item.kind}`} style={{ left: `${left}%`, width: `${width}%` }} title={`${item.kind === "gap" ? "Missing" : "Covered"}: ${item.label}`} />
        ))}
      </div>
      <figcaption className="tl-axis"><span>{firstDisplay}</span><span>{lastDisplay}</span></figcaption>
    </figure>
  );
}

/** Top-right card: what the uploaded tradebooks cover, where they do not, and how to fix it. Replaces stacked warning boxes. */
export function CoverageCard({ cols = 4 }: { cols?: Cols }) {
  const q = useImportStatus();
  const s = q.data;
  const batches = s?.batches ?? [];
  const gaps = s?.gaps ?? [];
  return (
    <BentoCard id="coverage" title="Tradebook coverage" icon={<CalendarCheck size={18} aria-hidden />} cols={cols}
      plain="Shows which dates your uploaded trade history covers, so you know where figures may be incomplete."
      action={<><AskAbout pin="Tradebook coverage" questions={["Summarize my import coverage gaps", "Which dates are missing from my trade history?"]} /><Link className="card-link" to={{ pathname: "/upload", hash: "previous" }}>Details</Link></>}>
      {q.isPending && <Skeleton label="Reading your uploads" rows={2} />}
      {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
      {s && batches.length === 0 && (
        <>
          <p className="bento-note">No tradebook has been uploaded yet. Upload a Zerodha CSV and the covered dates appear here.</p>
          <Link to="/upload" className="btn" style={{ textAlign: "center", textDecoration: "none" }}>Upload tradebook</Link>
        </>
      )}
      {s && batches.length > 0 && (
        <>
          <div className="tl-keys">
            <Pill tone="ok">{batches.length} {batches.length === 1 ? "upload" : "uploads"}</Pill>
            {s.rejected_rows_total > 0 ? <Pill tone="flag" title={s.warning ?? undefined}>{s.rejected_rows_total} rejected {s.rejected_rows_total === 1 ? "row" : "rows"}</Pill> : <Pill tone="info">No rejected rows</Pill>}
            {gaps.length > 0 ? <Pill tone="flag">{gaps.length} {gaps.length === 1 ? "gap" : "gaps"}</Pill> : <Pill tone="ok">No gaps</Pill>}
          </div>
          <HistoryStrip status={s} />
          <p className="tl-legend"><span><i className="sw cover" aria-hidden="true" /> Covered</span><span><i className="sw gap" aria-hidden="true" /> Missing</span></p>
          {gaps.length > 0 && (
            <ul className="cov-list" aria-label="Missing date ranges">
              {gaps.map((g) => <li key={g.from_date}><span>{g.text ?? `${g.from_display} to ${g.to_display}`}</span></li>)}
            </ul>
          )}
          {gaps.length > 0 && <Link to="/upload" className="btn" style={{ textAlign: "center", textDecoration: "none" }}>Upload missing CSV</Link>}
        </>
      )}
    </BentoCard>
  );
}
