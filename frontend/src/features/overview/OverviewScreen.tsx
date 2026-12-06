import { CaretDown } from "@phosphor-icons/react";
import { useEffect, useState, type ReactNode } from "react";

import { fetchAuditCard, useOverview } from "../../shared/api/queries";
import type { OverviewOut } from "../../shared/api/types";
import { downloadBlob, renderCardPng } from "../../shared/card";
import { Unavailable } from "../../shared/ui/Figure";
import { NextStep } from "../../shared/ui/NextStep";
import { TermHint } from "../../shared/ui/TermHint";
import { ErrorState, Skeleton } from "../../shared/ui/States";
import { displayName, setProfile, useProfile } from "../../app/profile";
import { useCopilot } from "../../app/copilotContext";
import { LogTradeButton } from "../trade/LogTradeDialog";
import { Band, FaqBand, TrustBand } from "./Bands";
import { ChargesCard } from "./ChargesCard";
import { CopilotCard } from "./CopilotCard";
import { CoverageCard } from "./CoverageCard";
import { HealthCard } from "./HealthCard";
import { QuietPlain } from "../../shared/ui/plainMode";
import { HeroCard } from "./HeroCard";
import { HoldingsPie } from "./HoldingsPie";
import { Glance } from "./Glance";
import { NextSteps } from "./NextSteps";

/** One labelled figure: the server's display string, or the word Unavailable with the server's reason. Never a blank or a bare 0. */
function Row({ label, value, display, reason, strong = false }: { label: ReactNode; value: string | null | undefined; display: string; reason?: string | null; strong?: boolean }) {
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

function Body({ o, onRetry }: { o: OverviewOut; onRetry: () => void }) {
  return (
    <>
      <Band id="ledger" title="What it shows. What it costs.">
        <div className="bento"><NextSteps /></div>
      </Band>
      <Band id="history" tone="soft" title="Every date, accounted for.">
        <div className="bento"><CoverageCard cols={12} /></div>
      </Band>
      <Band id="ask" tone="ask" title="Any number. One question away." lead="Pick an example or type your own. Nothing is sent until you press Ask.">
        <div className="bento"><CopilotCard cols={12} /></div>
      </Band>
      <Band id="money" title="Where it went. What it cost.">
        <div className="bento"><HeroCard o={o} cols={12} /></div>
        <div className="bento"><ChargesCard cols={6} /><HealthCard cols={6} /></div>
        <p className={o.status === "COMPLETE" ? "strip-note" : "warn"} role={o.status === "COMPLETE" ? undefined : "note"}>
          {o.freshness_text} {o.pacing_text}
        </p>
        {o.status !== "COMPLETE" && <p><NextStep retry={onRetry}>Refresh prices</NextStep></p>}
        {o.stale_sources > 0 && (
          <p className="warn" role="note">
            {o.stale_sources === 1 ? "One source has" : `${o.stale_sources} sources have`} not been updated for a while; its figure is as last entered.{" "}
            <NextStep to="/sources">Review sources</NextStep>
          </p>
        )}
      </Band>
      <Band id="detail" tone="soft" title="Every figure, as the server states it.">
        <details className="more">
          <summary>Show every figure<CaretDown className="ins-caret" size={16} aria-hidden /></summary>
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
                <Row label={<><TermHint term="realized">Profit you locked in</TermHint>, before charges</>} value={o.realized_gross} display={o.realized_gross_display} reason={o.realized_gross_unavailable_reason} />
                <Row label={<><TermHint term="realized">Profit you locked in</TermHint>, after estimated charges</>} value={o.realized_net} display={o.realized_net_display} reason={o.realized_net_unavailable_reason} strong />
                <Row label={<TermHint term="unrealized">Profit on paper</TermHint>} value={o.unrealized} display={o.unrealized_display} reason={o.unrealized_unavailable_reason} />
              </dl>
              <p className="strip-note">{o.charges_confidence_text}</p>
            </div>
          </section>

          <section className="sec" aria-labelledby="h-flow">
            <h2 id="h-flow">Trading cashflow<span className="h-sub">Sell value in, buy value out, before charges</span></h2>
            <div>
              <dl className="facts">
                <Row label="Money in from sales" value={o.credits} display={o.credits_display} />
                <Row label="Money out for purchases" value={o.debits} display={o.debits_display} />
                <Row label={<TermHint term="cashflow">Net money in or out</TermHint>} value={o.net_cashflow} display={o.net_cashflow_display} strong />
              </dl>
            </div>
          </section>
          <CardButton />
        </details>
      </Band>
    </>
  );
}

/** Motion on or reduced, next to the headline it affects: the same switch as the profile panel (the system setting is honoured as well). */
function MotionSwitch() {
  const [profile] = useProfile();
  return (
    <button type="button" className="motion-switch" aria-pressed={profile.reducedMotion} onClick={() => setProfile({ reducedMotion: !profile.reducedMotion })}>
      {profile.reducedMotion ? "Motion: reduced" : "Motion: on"}
    </button>
  );
}

export function OverviewScreen() {
  const [profile] = useProfile();
  const overview = useOverview();
  const copilot = useCopilot();
  useEffect(() => { document.title = "Overview · Alterfolio"; }, []);
  return (
    <div className="chapters">
      <section className="chapter chapter-hero" aria-label="Overview summary">
        <div className="hero-copy">
          <h1 className="eyebrow">Overview</h1>
          <p className="greeting-h">Welcome back, {displayName(profile)}</p>
          {profile.label.trim() && <p className="hero-label">{profile.label.trim()}</p>}
          <div className="cta-row">
            <LogTradeButton cta />
            <button type="button" className="cta ghost" onClick={() => copilot.open({ question: "", tool: "auto" })}>Ask Alterfolio</button>
            <MotionSwitch />
          </div>
        </div>
        <div className="hero-visual">
          <QuietPlain.Provider value><div className="bento"><HoldingsPie /></div></QuietPlain.Provider>
        </div>
      </section>
      <Glance />
      {overview.isPending && <Skeleton label="Fetching prices and balances" />}
      {overview.isError && <ErrorState error={overview.error} onRetry={() => void overview.refetch()} />}
      {overview.data && <Body o={overview.data} onRetry={() => void overview.refetch()} />}
      <TrustBand />
      <FaqBand />
    </div>
  );
}
