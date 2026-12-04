import { LockKey, SealCheck, SealWarning } from "@phosphor-icons/react";

import { useCharges, useFundamentalsAudit } from "../shared/api/queries";
import type { ChargesOut, ChecklistAuditOut } from "../shared/api/types";
import { Pill } from "../shared/ui/bento";

/** The 10Y G-Sec figure exactly as the server displays it, found on the earnings-yield check of any holding. Nothing is parsed from prose. */
export function benchmarkDisplay(audit: ChecklistAuditOut | undefined): string | null {
  for (const h of audit?.holdings ?? []) for (const g of h.groups) for (const c of g.checks) for (const m of c.metrics) if (m.name === "benchmark_yield" && m.value !== null) return m.display;
  return null;
}

function Rates({ charges, pending }: { charges: ChargesOut | undefined; pending: boolean }) {
  if (pending) return <Pill tone="muted">Checking rates</Pill>;
  if (!charges || charges.confidence === null) return <Pill tone="muted" title="No statutory charges rates file is configured.">No rates file</Pill>;
  if (charges.confidence === "VERIFIED_RATES") return <Pill tone="ok" icon={<SealCheck size={14} weight="fill" aria-hidden />} title={charges.confidence_text}>VERIFIED RATES · {charges.rates_verified_on}</Pill>;
  return <Pill tone="flag" icon={<SealWarning size={14} weight="fill" aria-hidden />} title={charges.confidence_text}>RATES NOT VERIFIED</Pill>;
}

/** Live system state on the right of the header: rates label, benchmark, and the privacy stance. Every value is a server string. */
export function TrustPills() {
  const charges = useCharges();
  const audit = useFundamentalsAudit();
  const gsec = benchmarkDisplay(audit.data);
  return (
    <div className="trust" aria-label="Trust and privacy status">
      <Rates charges={charges.data} pending={charges.isPending} />
      <span className="trust-more">
        <Pill tone="info" title={audit.data?.benchmark_text}>{gsec ? `10Y G-Sec: ${gsec}` : "10Y G-Sec benchmark"}</Pill>
        <Pill tone="info" icon={<LockKey size={14} aria-hidden />} title="Your ledger stays on this machine. A PAN is stored masked only.">Local-first · Masked PAN</Pill>
      </span>
    </div>
  );
}
