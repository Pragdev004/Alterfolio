import { ChartBar, SealCheck } from "@phosphor-icons/react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useCharges } from "../../shared/api/queries";
import type { OverviewOut } from "../../shared/api/types";
import { BentoCard, Pill, Stat, type Cols } from "../../shared/ui/bento";
import { signedFractions } from "../../shared/ui/geometry";
import { TermHint } from "../../shared/ui/TermHint";

interface Bar { key: string; label: string; short: string; value: string | null; display: string; reason?: string | null }

const PERIODS = ["1M", "6M", "1Y", "ALL"] as const;
const WHY_NO_PERIODS = "Period history is not available from the API yet, so only the lifetime figures are drawn.";

/** Bars over the lifetime parts the API provides. Height is geometry from the value; the number beside it is always the server's display. */
function Bars({ bars }: { bars: Bar[] }) {
  const fractions = signedFractions(bars.map((b) => b.value));
  const firstReady = bars.findIndex((b, i) => b.key === "net" && (fractions[i] ?? null) !== null);
  const [active, setActive] = useState(firstReady >= 0 ? firstReady : Math.max(0, fractions.findIndex((f) => f !== null)));
  const on = bars[active];
  return (
    <div className="bars" role="group" aria-label="Lifetime profit and loss parts">
      <div className="bars-base" aria-hidden="true" />
      {bars.map((b, i) => {
        const f = fractions[i] ?? null;
        const pct = f === null ? 0 : Math.round(Math.abs(f) * 100);
        const up = f !== null && f >= 0;
        const ready = f !== null;
        return (
          <div className="bar-col" key={b.key}>
            {i === active && ready && on && <span className="bar-tip"><Pill tone="info">{on.display}</Pill></span>}
            <div className="bar-zone">
              <div className="bar-half">
                {up && <button key={b.display} type="button" className={i === active ? "bar on" : "bar"} style={{ height: `${pct}%` }} aria-pressed={i === active} aria-label={`${b.label}: ${b.display}`} onClick={() => setActive(i)} onMouseEnter={() => setActive(i)} />}
                {!ready && <button type="button" className="bar" disabled style={{ height: "18%" }} aria-label={`${b.label}: Unavailable`} />}
              </div>
              <div className="bar-half down">
                {ready && !up && <button key={b.display} type="button" className={i === active ? "bar on" : "bar"} style={{ height: `${pct}%` }} aria-pressed={i === active} aria-label={`${b.label}: ${b.display}`} onClick={() => setActive(i)} onMouseEnter={() => setActive(i)} />}
              </div>
            </div>
            <span className="bar-label">{b.short}</span>
          </div>
        );
      })}
    </div>
  );
}

/** Top-left card: the portfolio at the latest price, the lifetime result, and the rates label that backs the net figure. */
export function HeroCard({ o, cols = 8 }: { o: OverviewOut; cols?: Cols }) {
  const charges = useCharges();
  const verified = charges.data?.confidence === "VERIFIED_RATES";
  const dp = charges.data?.totals;
  const bars: Bar[] = [
    { key: "gross", label: "Realized, before charges", short: "Before charges", value: o.realized_gross, display: o.realized_gross_display, reason: o.realized_gross_unavailable_reason },
    { key: "net", label: "Realized, after estimated charges", short: "After charges", value: o.realized_net, display: o.realized_net_display, reason: o.realized_net_unavailable_reason },
    { key: "unreal", label: "Unrealized", short: "Unrealized", value: o.unrealized, display: o.unrealized_display, reason: o.unrealized_unavailable_reason },
  ];
  return (
    <BentoCard id="hero" title="Portfolio value and performance" icon={<ChartBar size={18} aria-hidden />} cols={cols} className="hero"
      plain={o.realized_net !== null
        ? <>This is your actual profit after <TermHint term="charges">taxes and fees</TermHint>, not just the headline broker number.</>
        : <>Your profit after <TermHint term="charges">taxes and fees</TermHint> shows here once the cost of every holding is known.</>}
      action={
        <div className="range" role="group" aria-label="Period">
          {PERIODS.map((p) => (
            <button key={p} type="button" aria-pressed={p === "ALL"} disabled={p !== "ALL"} title={p === "ALL" ? "Lifetime of the ledger" : WHY_NO_PERIODS}>{p}</button>
          ))}
        </div>
      }>
      <div className="hero-headline">
        <dl className="stats hero-main">
          <Stat big label="Holdings at the latest price" display={o.holdings_value_display} unavailable={o.holdings_value === null} reason={o.holdings_value_unavailable_reason} />
        </dl>
        <dl className="stats hero-side">
          <Stat label={<TermHint term="realized">Realized, after charges</TermHint>} display={o.realized_net_display} unavailable={o.realized_net === null} reason={o.realized_net_unavailable_reason} />
        </dl>
      </div>
      <div className="hero-top">
        <div className="badges">
          {verified && <Pill tone="ok" icon={<SealCheck size={14} weight="fill" aria-hidden />} title={charges.data?.confidence_text}>VERIFIED RATES</Pill>}
          {charges.data && charges.data.confidence === "UNVERIFIED_RATES" && <Pill tone="flag" title={charges.data.confidence_text}>RATES NOT VERIFIED</Pill>}
          {dp && <Pill tone="info" title="Depository charge on sells, as estimated by the server.">DP charges {dp.dp_display}</Pill>}
        </div>
      </div>
      <Bars bars={bars} />
      <p className="bento-note">Lifetime parts only. 1M, 6M and 1Y need period history, which the API does not provide yet.</p>
      <dl className="stats">
        <Stat label={<TermHint term="unrealized">Unrealized</TermHint>} display={o.unrealized_display} unavailable={o.unrealized === null} reason={o.unrealized_unavailable_reason} />
        <Stat label="Net worth" display={o.net_worth_display} unavailable={o.net_worth === null} reason={o.net_worth_unavailable_reason}
          next={<Link className="card-link" to="/sources">Add balances</Link>} />
      </dl>
    </BentoCard>
  );
}
