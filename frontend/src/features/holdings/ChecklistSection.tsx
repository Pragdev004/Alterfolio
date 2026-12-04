import { useCopilot } from "../../app/copilotContext";
import { useFundamentalsAudit } from "../../shared/api/queries";
import type { ChecklistHoldingOut } from "../../shared/api/types";
import { Pill as Chip } from "../../shared/ui/bento";
import { ErrorState } from "../../shared/ui/States";
import { TermHint } from "../../shared/ui/TermHint";

/** PASS, FLAG and UNAVAILABLE are three different things: a pill each. Everything shown here was formatted by the server. */
function Pill({ status }: { status: string }) {
  return <Chip tone={status === "PASS" ? "ok" : status === "FLAG" ? "flag" : "muted"}>{status}</Chip>;
}

function Holding({ h }: { h: ChecklistHoldingOut }) {
  const copilot = useCopilot();
  return (
    <details className="checklist">
      <summary>
        <strong>{h.symbol}</strong>{h.name ? ` · ${h.name}` : ""} <span className="reason">{h.summary.text}</span>
        <span className="pill-row" style={{ marginTop: 6 }}>
          <Chip tone="ok">{h.summary.passed} passed</Chip>
          <Chip tone="flag">{h.summary.flagged} flagged</Chip>
          <Chip tone="muted">{h.summary.unavailable} unavailable</Chip>
        </span>
      </summary>
      {h.notes.map((n) => <p key={n} className="strip-note">{n}</p>)}
      {h.groups.map((g) => (
        <section key={g.id} aria-label={g.label}>
          <h4>{g.label}</h4>
          <ul className="checks">
            {g.checks.map((c) => (
              <li key={c.id}>
                <Pill status={c.status} /> <strong>{c.label}</strong>
                {c.metrics.length > 0 && (
                  <span className="metrics">{c.metrics.map((m) => <span key={m.name}> {m.label}: <span className="fig">{m.display}</span>.</span>)}</span>
                )}
                {c.reason && <span className="reason"> {c.reason}.</span>}
                {c.status === "UNAVAILABLE" && /\bbank/i.test(c.reason) && <Chip tone="muted">Normal for banks and NBFCs</Chip>}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {h.citations.length > 0 && (
        <section aria-label="Statements used">
          <h4>Statements used</h4>
          <ul>{h.citations.map((c) => (
            <li key={c.doc_id}><small>{c.doc_id} · year ended {c.period_end_display} · public from {c.filing_date_display} · {c.basis_text}</small></li>
          ))}</ul>
        </section>
      )}
      <p>
        <button type="button" className="btn" onClick={() => copilot.open({ question: h.copilot_question, tool: "fundamental_researcher", isin: h.isin })}>
          Audit fundamentals in Copilot
        </button>
      </p>
    </details>
  );
}

/** The Business and cash quality checklist, one expandable card per holding. */
const holdingMatches = (h: ChecklistHoldingOut, q: string) =>
  !q || [h.symbol, h.name ?? "", h.isin, ...h.groups.flatMap((g) => g.checks.flatMap((c) => [c.label, c.id]))].some((t) => t.toLowerCase().includes(q));

export function ChecklistSection({ query = "" }: { query?: string }) {
  const audit = useFundamentalsAudit();
  return (
    <section className="sec" aria-labelledby="h-checklist">
      <h2 id="h-checklist">Business and cash quality{audit.data && <span className="h-sub">As of {audit.data.as_of_display}</span>}</h2>
      <div>
        {audit.isPending && <p className="strip-note">Fetching the checklist…</p>}
        {audit.isError && <ErrorState error={audit.error} onRetry={() => void audit.refetch()} />}
        {audit.data && (
          <>
            <p className="strip-note">Simple checks in the <TermHint term="grahamBuffett">Graham-Buffett</TermHint> style on each company's reported numbers. A flag is a reason to look closer, not a verdict.</p>
            <p className="strip-note">{audit.data.disclaimer}</p>
            <p className="strip-note">{audit.data.benchmark_text}</p>
            {audit.data.empty_text && <p>{audit.data.empty_text}</p>}
            <div className="holding-grid">{audit.data.holdings.filter((h) => holdingMatches(h, query)).map((h) => <Holding key={h.isin} h={h} />)}</div>
          </>
        )}
      </div>
    </section>
  );
}
