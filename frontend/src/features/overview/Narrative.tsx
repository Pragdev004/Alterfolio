import { useCharges, useFundamentalsAudit, useImportStatus, useSummary } from "../../shared/api/queries";

/** One calm sentence about this ledger, put together only from facts the server already sent: how many trades, missing date ranges,
 * the estimated charges total, flagged checklist items. A fact that is missing is left out. No score, no grade, no verdict.
 * `gaps` says whether the history has missing ranges, so a notice can offer the timeline. Null until the trade count is known. */
export function useNarrative(): { text: string; issues: boolean } | null {
  const summary = useSummary();
  const status = useImportStatus();
  const charges = useCharges();
  const audit = useFundamentalsAudit();
  if (!summary.data) return null;
  const n = summary.data.total_trades;
  if (n === 0) return { text: "Your ledger is empty. Add a trade or upload a tradebook and Overview fills in from it.", issues: false };

  const parts: string[] = [`Your ledger holds ${n} ${n === 1 ? "trade" : "trades"}`];
  const gaps = (status.data?.gaps ?? []).length;
  const rejected = status.data?.rejected_rows_total ?? 0;
  if (status.data) parts.push(gaps > 0 ? `${gaps} date ${gaps === 1 ? "range is" : "ranges are"} missing from your history` : "your trade history has no missing date ranges");
  if (rejected > 0) parts.push(`${rejected} uploaded ${rejected === 1 ? "row was" : "rows were"} rejected, so some figures may be off`);
  if (charges.data?.totals && charges.data.status !== "UNAVAILABLE") parts.push(`estimated statutory charges come to ${charges.data.totals.total_display}`);
  const flagged = (audit.data?.holdings ?? []).reduce((k, h) => k + h.summary.flagged, 0);
  if (flagged > 0) parts.push(`${flagged} checklist ${flagged === 1 ? "item is" : "items are"} flagged for a closer look`);
  return { text: `${parts.join("; ")}.`, issues: gaps > 0 || rejected > 0 };
}
