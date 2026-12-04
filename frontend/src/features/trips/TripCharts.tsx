import { TrendDown } from "@phosphor-icons/react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useTrips } from "../../shared/api/queries";
import type { TripRow } from "../../shared/api/types";
import { BentoCard, Unavail } from "../../shared/ui/bento";
import { along, histogram, spread, splitAtZero, worstBelowZero } from "../../shared/ui/geometry";

/** The server's return text without its trailing note, for tight chart labels (the figure itself is untouched). */
const brief = (display: string | null) => (display === null ? null : display.replace(/\s*\(.*\)\s*$/, ""));

const tripPath = (t: TripRow) => `/trips/${encodeURIComponent(t.trip_id)}`;

/** Everything the charts need from the closed trips, computed once. Positions are geometry from each return; every word is the server's. */
export function useReturnStats(trips: readonly TripRow[]) {
  const values = trips.map((t) => t.actual_return.value);
  const { pos, zero, allNegative } = spread(values);
  const { below, atOrAbove } = splitAtZero(values);
  const known = pos.map((p, i) => ({ p, i })).filter((x): x is { p: number; i: number } => x.p !== null);
  const worst = known.reduce<{ p: number; i: number } | null>((a, b) => (a === null || b.p < a.p ? b : a), null);
  const best = known.reduce<{ p: number; i: number } | null>((a, b) => (a === null || b.p > a.p ? b : a), null);
  return { values, pos, zero, allNegative, below, atOrAbove, worstDisplay: worst ? brief(trips[worst.i]?.actual_return.display ?? null) : null, bestDisplay: best ? brief(trips[best.i]?.actual_return.display ?? null) : null, count: known.length };
}

/** How many trips closed at each level of return: losses on the left of the zero line, gains on the right. Bars are counts of trips. */
export function ReturnsHistogram({ trips, bins = 24 }: { trips: readonly TripRow[]; bins?: number }) {
  const s = useReturnStats(trips);
  if (s.count === 0) return <Unavail reason="No closed trip has a return yet." />;
  const counts = histogram(s.pos, bins);
  const top = counts.reduce((a, b) => Math.max(a, b), 0) || 1;
  return (
    <figure className="hist-fig">
      <div className="ret-hist" role="img" aria-label={`Returns of ${s.count} closed trips, from ${s.worstDisplay} to ${s.bestDisplay}: ${s.below} lost, ${s.atOrAbove} did not`}>
        {counts.map((c, i) => {
          const loss = s.zero !== null ? (i + 0.5) / bins < s.zero : s.allNegative;
          return <span key={i} className={loss ? "hist-bar loss" : "hist-bar gain"} style={{ height: `${c === 0 ? 0 : Math.max((c / top) * 100, 4)}%` }} />;
        })}
        {s.zero !== null && <span className="hist-zero" style={{ left: `${s.zero * 100}%` }}><i>0</i></span>}
      </div>
      <figcaption className="hist-axis" aria-hidden="true"><span>{s.worstDisplay}</span><span>{s.bestDisplay}</span></figcaption>
      <p className="glance-legend">
        <span><i className="sw loss" aria-hidden="true" />{s.below} closed at a loss</span>
        <span><i className="sw gain" aria-hidden="true" />{s.atOrAbove} did not</span>
      </p>
    </figure>
  );
}

const W = 720;
const H = 220;

/** Every closed trip as a dot: across by the day it closed, up and down by its return. The worst few are large and link to the trip. */
export function TripTimeline({ trips }: { trips: readonly TripRow[] }) {
  const s = useReturnStats(trips);
  if (s.count === 0) return null;
  const x = along(trips.map((t) => t.close_session.iso));
  const worstOrder = worstBelowZero(s.values, 8);
  const worstIdx = new Set(worstOrder);
  const px = (i: number) => 14 + (x[i] ?? 0) * (W - 28);
  const py = (p: number) => 12 + (1 - p) * (H - 24);
  const first = trips.reduce((a, b) => (a.close_session.iso <= b.close_session.iso ? a : b)).close_session.display;
  const last = trips.reduce((a, b) => (a.close_session.iso >= b.close_session.iso ? a : b)).close_session.display;
  return (
    <figure className="scatter-fig">
      <svg className="scatter" viewBox={`0 0 ${W} ${H}`} role="group" aria-label={`Each closed trip by close date, ${first} to ${last}, and return, ${s.worstDisplay} to ${s.bestDisplay}. The worst eight are numbered links, matching the list below.`}>
        {s.zero !== null && <line className="scatter-zero" x1="0" x2={W} y1={py(s.zero)} y2={py(s.zero)} />}
        {trips.map((t, i) => {
          const p = s.pos[i];
          if (p === null || p === undefined || worstIdx.has(i)) return null;
          const loss = s.zero !== null ? p < s.zero : s.allNegative;
          return <circle key={t.trip_id} className={loss ? "trip-dot loss" : "trip-dot gain"} cx={px(i)} cy={py(p)} r={3} aria-hidden="true" />;
        })}
        {worstOrder.map((i, rank) => {
          const t = trips[i]!;
          const p = s.pos[i] ?? 0;
          return (
            <Link key={t.trip_id} to={tripPath(t)} aria-label={`Number ${rank + 1} of the worst: open ${t.symbol} trip, return ${brief(t.actual_return.display)}`}>
              <circle className="trip-dot worst" cx={px(i)} cy={py(p)} r={10} />
              <text className="dot-label" x={px(i)} y={py(p) + 4.5} textAnchor="middle">{rank + 1}</text>
            </Link>
          );
        })}
      </svg>
      <figcaption className="hist-axis" aria-hidden="true"><span>{first}</span><span>{s.worstDisplay} to {s.bestDisplay}</span><span>{last}</span></figcaption>
    </figure>
  );
}

/** The trips that closed at the biggest losses, worst first, each one a link. Bars are sized against the worst of them. */
export function TroubleList({ trips }: { trips: readonly TripRow[] }) {
  const [more, setMore] = useState(false);
  const values = trips.map((t) => t.actual_return.value);
  const order = worstBelowZero(values, 30);
  if (order.length === 0) return <p className="bento-note">No closed trip ended at a loss.</p>;
  const { pos, zero } = spread(values);
  const shown = order.slice(0, more ? 30 : 10);
  const lowest = pos[order[0]!] ?? 0;
  const zeroAt = zero ?? 1;
  return (
    <div className="trouble">
      <h3 className="k-label">The trips that cost the most</h3>
      <ol className="trouble-list">
        {shown.map((i, rank) => {
          const t = trips[i]!;
          const p = pos[i] ?? 0;
          const w = zeroAt - lowest === 0 ? 100 : ((zeroAt - p) / (zeroAt - lowest)) * 100;
          return (
            <li key={t.trip_id}>
              <span className="tl-rank" aria-hidden="true">{rank + 1}</span>
              <span className="tl-what"><Link to={tripPath(t)}>{t.symbol}&nbsp;·&nbsp;{t.exchange}</Link><small>{t.open_session.display} to {t.close_session.display}</small></span>
              <span className="tl-bar" aria-hidden="true"><span style={{ width: `${Math.max(w, 3)}%` }} /></span>
              <strong className="tl-val"><TrendDown size={14} aria-hidden /> {brief(t.actual_return.display)}</strong>
            </li>
          );
        })}
      </ol>
      <p className="glance-legend">
        {order.length > 10 && <button type="button" className="btn-link" aria-expanded={more} onClick={() => setMore((m) => !m)}>{more ? "Show fewer" : `Show ${order.length - 10} more`}</button>}
        <Link className="card-link" to="/trips">All trips</Link>
        <span>Returns are percentages with fees excluded. The rupee cost of habits is under Habit costs.</span>
      </p>
    </div>
  );
}

/** Holdings & Habits section: the shape of all closed trips, when they went wrong, then the worst ones to open. */
export function TroubleCard() {
  const q = useTrips(null);
  const trips = q.data?.trips ?? [];
  return (
    <div className="bento">
      <BentoCard id="trouble" title="Where trades went wrong" icon={<TrendDown size={18} aria-hidden />} cols={12}
        plain="Every closed trip, drawn by how it ended and when, with the worst ones listed below.">
        {q.isPending && <p className="bento-note">Reading your trips</p>}
        {q.isError && <p className="bento-note">Trips could not load. <button type="button" className="btn-link" onClick={() => void q.refetch()}>Try again</button></p>}
        {q.data && trips.length === 0 && <Unavail reason="No position has been fully sold yet, so there are no closed trips." action={<Link className="card-link" to="/upload">Add trades</Link>} />}
        {trips.length > 0 && (
          <>
            <div className="trouble-charts">
              <div><h3 className="k-label">How trips ended</h3><ReturnsHistogram trips={trips} /></div>
              <div><h3 className="k-label">When they went wrong</h3><TripTimeline trips={trips} /></div>
            </div>
            <TroubleList trips={trips} />
          </>
        )}
      </BentoCard>
    </div>
  );
}
