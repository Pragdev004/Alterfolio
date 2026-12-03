import { useState } from "react";

import { useBreakdown } from "../../shared/api/queries";
import type { BreakdownIn } from "../../shared/api/types";
import { ErrorState } from "../../shared/ui/States";

const KINDS: { id: BreakdownIn["kind"]; label: string }[] = [
  { id: "holding", label: "One holding" },
  { id: "date_range", label: "A date range" },
  { id: "batch", label: "One import" },
  { id: "cashflow", label: "Cash in and out by month" },
];

/** Exact tables from your ledger, no model involved. Every cell is the server's `display` text. */
export function BreakdownTab() {
  const run = useBreakdown();
  const [kind, setKind] = useState<BreakdownIn["kind"]>("holding");
  const [isin, setIsin] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [batch, setBatch] = useState("");
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const body: BreakdownIn = { kind };
    if (kind === "holding") body.isin = isin.trim();
    if (kind === "date_range" || kind === "cashflow") { body.from_date = from; body.to_date = to; }
    if (kind === "batch") body.batch_id = batch.trim();
    run.mutate(body);
  };
  const out = run.data;
  return (
    <>
      <div className="title"><h1>Breakdown</h1><span className="sub">Exact tables, no model</span></div>
      <form onSubmit={submit} aria-label="Breakdown">
        <p>
          <label htmlFor="bd-kind"><span className="k-label">What to break down</span></label>{" "}
          <select id="bd-kind" value={kind} onChange={(e) => { setKind(e.target.value as BreakdownIn["kind"]); run.reset(); }}>
            {KINDS.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}
          </select>
        </p>
        {kind === "holding" && <p><label htmlFor="bd-isin"><span className="k-label">ISIN</span></label> <input id="bd-isin" value={isin} maxLength={12} onChange={(e) => setIsin(e.target.value.toUpperCase())} /></p>}
        {kind === "batch" && <p><label htmlFor="bd-batch"><span className="k-label">Import id</span></label> <input id="bd-batch" value={batch} onChange={(e) => setBatch(e.target.value)} /></p>}
        {(kind === "date_range" || kind === "cashflow") && (
          <p>
            <label htmlFor="bd-from"><span className="k-label">From</span></label> <input id="bd-from" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />{" "}
            <label htmlFor="bd-to"><span className="k-label">To</span></label> <input id="bd-to" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
            <small> Both dates are required.</small>
          </p>
        )}
        <p><button type="submit" className="btn" disabled={run.isPending || (kind === "holding" && !isin.trim()) || (kind === "batch" && !batch.trim()) || ((kind === "date_range" || kind === "cashflow") && !(from && to))}>Show breakdown</button></p>
      </form>
      {run.isError && <ErrorState error={run.error} />}
      {out && (
        <section className="sec" aria-label="Breakdown result">
          <h2>{out.title}</h2>
          {out.notes.map((n) => <p key={n} className="strip-note">{n}</p>)}
          <table>
            <thead><tr>{out.columns.map((c) => <th key={c} scope="col">{c}</th>)}</tr></thead>
            <tbody>{out.rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell.display}</td>)}</tr>)}</tbody>
            {out.totals.length > 0 && <tfoot>{out.totals.map((t) => <tr key={t.label}><th scope="row">{t.label}</th><td>{t.display}</td></tr>)}</tfoot>}
          </table>
        </section>
      )}
    </>
  );
}
