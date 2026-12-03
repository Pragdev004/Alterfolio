import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchAuditCard, useOverview } from "../../shared/api/queries";
import type { OverviewOut } from "../../shared/api/types";
import { downloadBlob, renderCardPng } from "../../shared/card";
import { Unavailable } from "../../shared/ui/Figure";
import { RejectedRowsWarning } from "../../shared/ui/Notices";
import { ErrorState, Skeleton } from "../../shared/ui/States";

/** One labelled figure: the server's display string, or the word Unavailable with the server's reason. Never a blank or a bare 0. */
function Row({ label, value, display, reason, strong = false }: { label: string; value: string | null | undefined; display: string; reason?: string | null; strong?: boolean }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {value === null || value === undefined ? <Unavailable /> : <span className={strong ? "fig strong" : "fig"}>{display}</span>}
        {(value === null || value === undefined) && reason ? <span className="reason"> {reason}</span> : null}
      </dd>
    </div>
  );
}

function CardButton() {
  const [state, setState] = useState<"idle" | "working" | "error">("idle");
  const save = async () => {
    setState("working");
    try {
      downloadBlob(await renderCardPng(await fetchAuditCard()), "alterfolio-audit.png");
      setState("idle");
    } catch {
      setState("error");
    }
  };
  return (
    <p>
      <button type="button" className="btn" onClick={() => void save()} disabled={state === "working"}>
        {state === "working" ? "Preparing the card…" : "Download audit card (PNG)"}
      </button>
      <span className="strip-note"> The card is drawn in your browser from the server&apos;s text. It names no account, ISIN or PAN, and nothing is uploaded.</span>
      {state === "error" && <span role="alert" className="reason"> The card could not be prepared. Try again.</span>}
    </p>
  );
}

function Body({ o }: { o: OverviewOut }) {
  return (
    <>
      <p className={o.status === "COMPLETE" ? "strip-note" : "warn"} role={o.status === "COMPLETE" ? undefined : "note"}>
        {o.freshness_text} {o.pacing_text}
      </p>
      {o.stale_sources > 0 && (
        <p className="warn" role="note">
          {o.stale_sources === 1 ? "One source has" : `${o.stale_sources} sources have`} not been updated for a while; its figure is as last entered.{" "}
          <Link to="/sources">Review sources</Link>
        </p>
      )}

      <section className="sec" aria-labelledby="h-worth">
        <h2 id="h-worth">Net worth<span className="h-sub">Assets less liabilities, only when both are known</span></h2>
        <div>
          <dl className="facts">
            <Row label="Total assets" value={o.total_assets} display={o.total_assets_display} reason={o.total_assets_unavailable_reason} strong />
            <Row label="Holdings at the latest price" value={o.holdings_value} display={o.holdings_value_display} reason={o.holdings_value_unavailable_reason} />
            <Row label="Balances you entered" value={o.typed_assets} display={o.typed_assets_display} reason={o.typed_assets_unavailable_reason} />
            <Row label="Liabilities" value={o.liabilities} display={o.liabilities_display} reason={o.liabilities_unavailable_reason} strong />
            <Row label="Net worth" value={o.net_worth} display={o.net_worth_display} reason={o.net_worth_unavailable_reason} strong />
          </dl>
        </div>
        <aside className="margin" aria-label="Notes on net worth">
          <h3>Read with care</h3>
          <ul>{o.notes.map((n) => <li key={n}>{n}</li>)}</ul>
        </aside>
      </section>

      <section className="sec" aria-labelledby="h-pnl">
        <h2 id="h-pnl">Profit and loss<span className="h-sub">Realized from your trades, unrealized at the latest price</span></h2>
        <div>
          <dl className="facts">
            <Row label="Realized, before charges" value={o.realized_gross} display={o.realized_gross_display} reason={o.realized_gross_unavailable_reason} />
            <Row label="Realized, after estimated charges" value={o.realized_net} display={o.realized_net_display} reason={o.realized_net_unavailable_reason} strong />
            <Row label="Unrealized" value={o.unrealized} display={o.unrealized_display} reason={o.unrealized_unavailable_reason} />
          </dl>
          <p className="strip-note">{o.charges_confidence_text}</p>
        </div>
      </section>

      <section className="sec" aria-labelledby="h-flow">
        <h2 id="h-flow">Trading cashflow<span className="h-sub">Sell value in, buy value out, before charges</span></h2>
        <div>
          <dl className="facts">
            <Row label="Credits (sells)" value={o.credits} display={o.credits_display} />
            <Row label="Debits (buys)" value={o.debits} display={o.debits_display} />
            <Row label="Net trading cashflow" value={o.net_cashflow} display={o.net_cashflow_display} strong />
          </dl>
        </div>
      </section>
      <CardButton />
    </>
  );
}

export function OverviewScreen() {
  const overview = useOverview();
  useEffect(() => { document.title = "Overview · Alterfolio"; }, []);
  return (
    <>
      <div className="title"><h1>Overview</h1><span className="sub">Where you stand today, calmly</span></div>
      <RejectedRowsWarning />
      {overview.isPending && <Skeleton label="Fetching prices and balances" />}
      {overview.isError && <ErrorState error={overview.error} onRetry={() => void overview.refetch()} />}
      {overview.data && <Body o={overview.data} />}
    </>
  );
}
