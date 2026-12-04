import { CalendarX, Eye, FileArrowUp, ListChecks, PlusCircle } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { useLogTradeDialog } from "../../app/logTradeContext";
import { useBiases, useCas, useCharges, useFundamentalsAudit, useImportStatus, useSummary } from "../../shared/api/queries";
import { AskAbout } from "../../shared/ui/AskAbout";
import { BentoCard, type Tone } from "../../shared/ui/bento";
import { InsightRow } from "../../shared/ui/InsightRow";
import { TermHint } from "../../shared/ui/TermHint";

const HABITS: Record<string, string> = { DISPOSITION: "Disposition", CHASING: "Chasing", OVERTRADING: "Overtrading" };

interface Item { id: string; icon: ReactNode; label: string; status: string; tone: Tone; text: ReactNode; evidence?: ReactNode; action: ReactNode }

/** What to do next, and what the numbers already show, as insight rows drawn only from this ledger's own API state. It names a process (upload this,
 * review that), never a security to trade, a price target or a forecast. Every figure is a server display string or a count the server sent. */
export function NextSteps() {
  const open = useLogTradeDialog().open;
  const summary = useSummary();
  const status = useImportStatus();
  const cas = useCas();
  const audit = useFundamentalsAudit();
  const charges = useCharges();
  const biases = useBiases(null);

  const noTrades = summary.data?.total_trades === 0;
  const steps: Item[] = [];
  const seen: Item[] = [];

  if (noTrades) {
    steps.push({
      id: "first", icon: <PlusCircle size={20} />, label: "First trade", status: "To do", tone: "flag",
      text: "Start with one trade. Log it by hand or upload a Zerodha tradebook CSV, and everything on this page fills in from your trades.",
      action: <><button type="button" className="btn btn-compact" onClick={open}>Log your first trade</button> <Link className="card-link" to="/upload">Upload a Zerodha CSV</Link></>,
    });
  } else if (summary.data) {
    const gaps = status.data?.gaps ?? [];
    const rejected = status.data?.rejected_rows_total ?? 0;
    if (gaps.length > 0) {
      steps.push({
        id: "gaps", icon: <CalendarX size={20} />, label: "Trade history", status: "To do", tone: "flag",
        text: "Some date ranges are missing from your trade history. Upload those CSVs for an accurate picture.",
        evidence: <ul>{gaps.map((g) => <li key={g.from_date}>{g.text ?? `${g.from_display} to ${g.to_display}`}</li>)}</ul>,
        action: <Link className="card-link" to="/upload">Upload missing CSVs</Link>,
      });
    } else if (rejected > 0) {
      steps.push({
        id: "rejected", icon: <CalendarX size={20} />, label: "Upload results", status: "To do", tone: "flag",
        text: "Some rows in your uploads were rejected, so a few figures may be off. Check which rows and why.",
        evidence: status.data?.warning ? <p>{status.data.warning}</p> : undefined,
        action: <Link className="card-link" to={{ pathname: "/upload", hash: "previous" }}>Review the upload results</Link>,
      });
    }
    if (cas.data && !cas.data.snapshot) {
      steps.push({
        id: "cas", icon: <FileArrowUp size={20} />, label: "Statement", status: "To do", tone: "flag",
        text: "Check if you hold mutual funds or shares outside this tradebook. A CAS statement shows them, and its password is never saved.",
        evidence: <p>What is a <TermHint term="cas">CAS</TermHint>? Open the dotted-underline word for a plain-English definition.</p>,
        action: <Link className="card-link" to="/sources">Add a CAS statement</Link>,
      });
    }
    if (charges.data?.totals && charges.data.status !== "UNAVAILABLE") {
      seen.push({
        id: "charges", icon: <Eye size={20} />, label: "Statutory charges", status: "Measured", tone: "info",
        text: <>Estimated statutory charges on your ledger: <strong>{charges.data.totals.total_display}</strong>.</>,
        evidence: <p>{charges.data.confidence_text} <TermHint term="charges">What are statutory charges?</TermHint></p>,
        action: <Link className="card-link" to={{ pathname: "/overview", hash: "charges" }}>See where charges go</Link>,
      });
    }
    const flaggedHoldings = (audit.data?.holdings ?? []).filter((h) => h.summary.flagged > 0);
    const flagged = flaggedHoldings.reduce((n, h) => n + h.summary.flagged, 0);
    if (flagged > 0) {
      seen.push({
        id: "flags", icon: <ListChecks size={20} />, label: "Checklist", status: "Review", tone: "flag",
        text: <>{flagged} {flagged === 1 ? "checklist item is" : "checklist items are"} flagged for a closer look.</>,
        evidence: <ul>{flaggedHoldings.map((h) => <li key={h.isin}>{h.symbol}: {h.summary.text}</li>)}</ul>,
        action: <Link className="card-link" to={{ pathname: "/holdings", hash: "h-checklist" }}>Open the checklist</Link>,
      });
    }
    const measured = (biases.data?.biases ?? []).filter((b) => b.cost_inr.value !== null);
    if (measured.length > 0) {
      seen.push({
        id: "habits", icon: <Eye size={20} />, label: "Habit costs", status: "Measured", tone: "info",
        text: <>Habit costs measured from your trades: {measured.map((b, i) => <span key={b.kind}>{i > 0 ? ", " : ""}{HABITS[b.kind] ?? b.kind} <strong>{b.cost_inr.display}</strong></span>)}.</>,
        evidence: <p>These are <TermHint term="bias">behavioral biases</TermHint>, measured from the order and timing of your own trades.</p>,
        action: <Link className="card-link" to={{ pathname: "/holdings", hash: "bias" }}>Review your habits</Link>,
      });
    }
  }

  const ready = summary.data !== undefined;
  const calm = ready && steps.length === 0 && seen.length === 0 && !noTrades;
  return (
    <BentoCard id="next" title="Your portfolio checklist" icon={<ListChecks size={18} aria-hidden />} cols={12} className="nextsteps"
      action={<AskAbout pin="Portfolio checklist" questions={["What do my checklist items mean?", "Which of my checks are flagged?"]} />}
      plain="What to do next and what your numbers already show, based on what is in your ledger today.">
      {!ready && <p className="bento-note">Reading your ledger</p>}
      {steps.length > 0 && (
        <section aria-label="Next steps">
          <h3 className="k-label">Next steps</h3>
          <ul className="steps">{steps.map(({ id, ...item }) => <InsightRow key={id} {...item} meaning={item.text} />)}</ul>
        </section>
      )}
      {seen.length > 0 && (
        <section aria-label="What the numbers show">
          <h3 className="k-label">What the numbers show</h3>
          <ul className="steps">{seen.map(({ id, ...item }) => <InsightRow key={id} {...item} meaning={item.text} />)}</ul>
        </section>
      )}
      {calm && <p className="bento-note">Nothing needs your attention right now. Your trade history, statements and checks are all in place.</p>}
    </BentoCard>
  );
}
