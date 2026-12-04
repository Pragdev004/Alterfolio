import { useCas, useImportStatus, useSummary } from "../../shared/api/queries";

/** The three set-up checks, in order (trades recorded, history without gaps or rejected rows, a statement added), or null while any is loading. */
export function useSetupSteps(): boolean[] | null {
  const summary = useSummary();
  const status = useImportStatus();
  const cas = useCas();
  if (!summary.data || !status.data || !cas.data) return null;
  return [summary.data.total_trades > 0, status.data.batches.length > 0 && (status.data.gaps ?? []).length === 0 && status.data.rejected_rows_total === 0, Boolean(cas.data.snapshot)];
}
