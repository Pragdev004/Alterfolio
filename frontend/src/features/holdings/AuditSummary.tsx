import { Eye } from "@phosphor-icons/react";
import { Link } from "react-router-dom";

import { benchmarkDisplay } from "../../app/TrustPills";
import { useBiases, useFundamentalsAudit, useTrips } from "../../shared/api/queries";
import { BentoCard, Pill, Unavail } from "../../shared/ui/bento";
import { Figure } from "../../shared/ui/Figure";
import { AskAbout } from "../../shared/ui/AskAbout";
import { InsightRow } from "../../shared/ui/InsightRow";
import { TermHint } from "../../shared/ui/TermHint";

const NAMES: Record<string, string> = { DISPOSITION: "Disposition", CHASING: "Chasing", OVERTRADING: "Overtrading" };

/** Three cards above the holdings: how the trips compare with chance, what the habits cost, and the yield benchmark the checklist uses.
 * Every figure is the server's; a missing one says Unavailable with its reason. */
export function AuditSummary() {
  const trips = useTrips(null);
  const biases = useBiases(null);
  const audit = useFundamentalsAudit();
  const alt = trips.data?.summary.ALT;
  const gsec = benchmarkDisplay(audit.data);
  return (
    <div className="bento" aria-label="Audit summary">
      <BentoCard id="skill" title="Skill versus luck" cols={4} action={<Link className="card-link" to="/trips">Trips</Link>}
        plain={<>Tests whether your results look like <TermHint term="skillLuck">skill or luck</TermHint>.</>}>
        {alt ? (
          <>
            <dl className="stats" style={{ gridTemplateColumns: "1fr" }}>
              <div className="stat">
                <dt>Mean percentile against alternatives</dt>
                <dd>
                  {alt.mean_percentile.value === null || !alt.sample.enough
                    ? <Unavail reason={alt.mean_percentile.reason_text}
                        why={`Needs at least ${alt.sample.needed} completed round trips (a position fully exited) to measure skill against luck.`}
                        action={<Link className="card-link" to="/upload">Upload older tradebooks</Link>} />
                    : <Figure n={alt.mean_percentile} strong />}
                </dd>
              </div>
            </dl>
            <div className="badges">
              <Pill tone={alt.sample.enough ? "ok" : "flag"}>{alt.sample.text}</Pill>
            </div>
            {alt.mean_excess_direction_text && <p className="bento-note">{alt.mean_excess_direction_text}</p>}
          </>
        ) : <p className="bento-note">{trips.isError ? "Trip comparison could not load." : "Reading your trips"}</p>}
      </BentoCard>
      <BentoCard id="bias" title="Behavioural bias cost" cols={4}
        action={<><AskAbout pin="Behavioural bias cost" questions={["Explain my disposition, chasing and overtrading costs", "How were my habit costs measured?"]} /><Link className="card-link" to="/costs">Costs</Link></>}
        plain={<><TermHint term="bias">Habits</TermHint> that quietly cost money, measured from your own trades.</>}>
        {biases.data ? (
          <ul className="steps" aria-label="Cost of each habit">
            {biases.data.biases.map((b) => (
              <InsightRow key={b.kind} icon={<Eye size={20} />} label={NAMES[b.kind] ?? b.kind}
                status={b.cost_inr.value === null ? "Unavailable" : "Measured"} tone={b.cost_inr.value === null ? "muted" : "info"}
                meaning={<><Figure n={b.cost_inr} strong />{b.cost_inr.value === null && b.cost_inr.reason_text ? <span className="reason"> {b.cost_inr.reason_text}</span> : null}</>}
                evidence={<p>A <TermHint term="bias">behavioral bias</TermHint> cost is measured from the order and timing of your own trades.</p>} />
            ))}
          </ul>
        ) : <p className="bento-note">{biases.isError ? "Habit costs could not load." : "Reading your habits"}</p>}
      </BentoCard>
      <BentoCard id="bench" title="Checklist benchmark" cols={4}
        plain={<>The safe-return yardstick, the <TermHint term="gsec">10-year government bond yield</TermHint>, that the checklist compares companies with.</>}>
        <div className="badges">
          <Pill tone="info">{gsec ? `10Y G-Sec: ${gsec}` : "10Y G-Sec benchmark"}</Pill>
        </div>
        <p className="bento-note">{audit.data?.benchmark_text ?? "Reading the benchmark"}</p>
        <p className="bento-note">Review triggers only: never a valuation, a price target or advice.</p>
      </BentoCard>
    </div>
  );
}
