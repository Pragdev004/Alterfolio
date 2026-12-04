import { Receipt } from "@phosphor-icons/react";
import { useState } from "react";

import { useCharges } from "../../shared/api/queries";
import type { ChargeTotals } from "../../shared/api/types";
import { AskAbout } from "../../shared/ui/AskAbout";
import { BentoCard, Pill, type Cols } from "../../shared/ui/bento";
import { shares } from "../../shared/ui/geometry";
import { TermHint } from "../../shared/ui/TermHint";
import { ErrorState, Skeleton } from "../../shared/ui/States";

export const R = 70;
export const CIRC = 2 * Math.PI * R;

export function parts(t: ChargeTotals) {
  return [
    { key: "stt", label: "STT", value: t.stt, display: t.stt_display },
    { key: "stamp", label: "Stamp duty", value: t.stamp_duty, display: t.stamp_duty_display },
    { key: "exch", label: "Exchange fees", value: t.exchange_txn, display: t.exchange_txn_display },
    { key: "sebi", label: "SEBI fee", value: t.sebi, display: t.sebi_display },
    { key: "gst", label: "GST", value: t.gst, display: t.gst_display },
    { key: "brok", label: "Brokerage", value: t.brokerage, display: t.brokerage_display },
    { key: "dp", label: "DP charges", value: t.dp, display: t.dp_display },
  ];
}

/** The seven statutory charge parts as a ring. Segment length is geometry from each part's value; the centre and legend are server strings. */
function Ring({ t }: { t: ChargeTotals }) {
  const items = parts(t);
  const frac = shares(items.map((i) => i.value));
  const [hover, setHover] = useState<number | null>(null);
  const lengths = frac.map((f) => f * CIRC);
  const starts = lengths.map((_, i) => lengths.slice(0, i).reduce((a, b) => a + b, 0));
  const on = hover === null ? null : items[hover];
  return (
    <div className="donut-wrap">
      <div className="donut" key={t.total_display} role="img" aria-label={`Charges by part, total ${t.total_display}`}>
        <svg viewBox="0 0 180 180" aria-hidden="true">
          <circle cx="90" cy="90" r={R} stroke="var(--paper-2)" />
          {items.map((it, i) => {
            const len = lengths[i] ?? 0;
            return (
              <circle key={it.key} className={hover !== null && hover !== i ? "seg dim" : "seg"} cx="90" cy="90" r={R} stroke={`var(--c${i + 1})`} strokeLinecap="butt"
                strokeDasharray={`${Math.max(len - 2, 0)} ${CIRC - Math.max(len - 2, 0)}`} strokeDashoffset={-(starts[i] ?? 0)} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} />
            );
          })}
        </svg>
        <div className="donut-center" aria-hidden="true">
          <span className="k">{on ? on.label : "Total charges"}</span>
          <span className="v">{on ? on.display : t.total_display}</span>
        </div>
      </div>
      <ul className="legend-list" aria-label="Charge parts">
        {items.map((it, i) => (
          <li key={it.key} className={hover === i ? "on" : undefined} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            <span className="dot" style={{ background: `var(--c${i + 1})` }} aria-hidden="true" />
            <span>{it.label}</span>
            <span>{it.display}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Bottom-centre card: where the statutory charges on the ledger go. Unavailable and not-needed states say why in the server's words. */
export function ChargesCard({ cols = 4 }: { cols?: Cols }) {
  const q = useCharges();
  const c = q.data;
  return (
    <BentoCard id="charges" title="Where charges go" icon={<Receipt size={18} aria-hidden />} cols={cols}
      action={<AskAbout pin="Statutory charges" questions={["Explain my statutory charge drag", "Which charges are estimated, and how?"]} />}
      plain={<>Every trade carries <TermHint term="charges">statutory charges</TermHint>. This shows which kinds add up the most.</>}>
      <p className="bento-note"><TermHint term="charges">What are statutory charges?</TermHint></p>
      {q.isPending && <Skeleton label="Estimating charges" rows={2} />}
      {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
      {c && c.totals && c.status !== "UNAVAILABLE" && (
        <>
          <Ring t={c.totals} />
          <div className="badges">
            <Pill tone={c.confidence === "VERIFIED_RATES" ? "ok" : "flag"}>{c.confidence === "VERIFIED_RATES" ? `Verified rates · ${c.rates_verified_on}` : "Rates not verified"}</Pill>
            <Pill tone="info">{c.trades_estimated} {c.trades_estimated === 1 ? "trade" : "trades"} estimated</Pill>
          </div>
          <p className="bento-note">{c.confidence_text}</p>
        </>
      )}
      {c && (!c.totals || c.status === "UNAVAILABLE") && (
        <>
          <p><span className="na">Unavailable</span></p>
          <p className="bento-note">{c.status_text}</p>
        </>
      )}
    </BentoCard>
  );
}
