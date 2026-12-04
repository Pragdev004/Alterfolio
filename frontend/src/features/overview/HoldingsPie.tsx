import { MinusCircle } from "@phosphor-icons/react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useSummary } from "../../shared/api/queries";
import type { SummaryHolding } from "../../shared/api/types";
import { BentoCard, Unavail } from "../../shared/ui/bento";
import { shares } from "../../shared/ui/geometry";
import { CIRC, R } from "./ChargesCard";

type Basis = "market" | "invested";
const SHOWN = 6;

const nameOf = (h: SummaryHolding) => h.name ?? h.listings[0]?.symbol ?? h.isin ?? "Holding";

/** What you hold, as a pie. Slice size is each holding's share of the whole, drawn from its value; every label and amount is the server's text.
 * Holdings with no price cannot be sized by market value, so they are named as left out, never guessed. The smallest ones are grouped by count only. */
export function HoldingsPie() {
  const q = useSummary();
  const [basis, setBasis] = useState<Basis>("market");
  const [hover, setHover] = useState<number | null>(null);
  const s = q.data;
  const holdings = s?.holdings ?? [];
  const valueOf = (h: SummaryHolding) => (basis === "market" ? h.market_value : h.invested_amount);
  const shownOf = (h: SummaryHolding) => (basis === "market" ? h.market_value_display : h.invested_amount_display);
  const sized = holdings.filter((h) => valueOf(h) !== null);
  const unsized = holdings.length - sized.length;
  const frac = shares(sized.map((h) => valueOf(h) ?? "0"));
  const ranked = sized.map((h, i) => ({ h, f: frac[i] ?? 0 })).filter((x) => x.f > 0).sort((a, b) => b.f - a.f);
  const top = ranked.slice(0, SHOWN);
  const rest = ranked.slice(SHOWN);
  const slices = [...top.map((x, i) => ({ key: x.h.isin ?? nameOf(x.h), label: nameOf(x.h), display: shownOf(x.h), f: x.f, color: `var(--c${i + 1})` })),
    ...(rest.length > 0 ? [{ key: "rest", label: `${rest.length} smaller ${rest.length === 1 ? "holding" : "holdings"}`, display: "", f: rest.reduce((a, b) => a + b.f, 0), color: "var(--rule-ink)" }] : [])];
  const lengths = slices.map((x) => x.f * CIRC);
  const starts = lengths.map((_, i) => lengths.slice(0, i).reduce((a, b) => a + b, 0));
  const total = s ? (basis === "market" ? s.total_market_value_display : s.total_invested_display) : "";
  const on = hover === null ? null : slices[hover];
  return (
    <BentoCard id="holdings-pie" title="What you hold" cols={12} className="pie-card"
      plain="Each holding's share of your portfolio, so you can see what dominates it."
      action={<Link className="card-link" to="/holdings">Open holdings</Link>}>
      {q.isPending && <p className="bento-note">Reading your holdings</p>}
      {q.isError && <p className="bento-note">Holdings could not load. <button type="button" className="btn-link" onClick={() => void q.refetch()}>Try again</button></p>}
      {s && holdings.length === 0 && <Unavail reason="You hold nothing yet." action={<Link className="card-link" to="/upload">Add trades</Link>} />}
      {s && holdings.length > 0 && (
        <>
          <div className="seg-switch" role="group" aria-label="Size the pie by">
            <button type="button" aria-pressed={basis === "market"} onClick={() => setBasis("market")}>Market value</button>
            <button type="button" aria-pressed={basis === "invested"} onClick={() => setBasis("invested")}>Amount invested</button>
          </div>
          {slices.length === 0 ? (
            <Unavail reason={basis === "market" ? "No holding has a price yet, so there is nothing to size." : "No holding has an invested amount."} />
          ) : (
            <div className="donut-wrap pie">
              <div className="donut pie-donut" role="img" key={`${basis}-${total}`} aria-label={`What you hold by ${basis === "market" ? "market value" : "amount invested"}, total ${total}: ${slices.map((x) => x.label).join(", ")}`}>
                <svg viewBox="0 0 180 180" aria-hidden="true">
                  <circle cx="90" cy="90" r={R} stroke="var(--paper-2)" />
                  {slices.map((x, i) => {
                    const len = Math.max((lengths[i] ?? 0) - 2, 0);
                    return <circle key={x.key} className={hover !== null && hover !== i ? "seg dim" : "seg"} cx="90" cy="90" r={R} stroke={x.color} strokeLinecap="butt"
                      strokeDasharray={`${len} ${CIRC - len}`} strokeDashoffset={-(starts[i] ?? 0)} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} />;
                  })}
                </svg>
                <div className="donut-center" aria-hidden="true">
                  <span className="k">{on ? on.label : basis === "market" ? "Market value" : "Invested"}</span>
                  <span className="v">{on && on.display ? on.display : total}</span>
                </div>
              </div>
              <ul className="legend-list" aria-label="Holdings by size">
                {slices.map((x, i) => (
                  <li key={x.key} className={hover === i ? "on" : undefined} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                    <span className="dot" style={{ background: x.color }} aria-hidden="true" />
                    <span>{x.label}</span>
                    <span>{x.display}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {unsized > 0 && basis === "market" && (
            <p className="glance-legend"><span><MinusCircle size={14} weight="fill" aria-hidden />{unsized} {unsized === 1 ? "holding has" : "holdings have"} no price, so {unsized === 1 ? "it is" : "they are"} not in the pie. Try Amount invested.</span></p>
          )}
        </>
      )}
    </BentoCard>
  );
}
