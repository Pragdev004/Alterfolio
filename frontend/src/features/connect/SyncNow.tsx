import { ArrowsClockwise } from "@phosphor-icons/react";

import { ApiError } from "../../shared/api/errors";
import { useSyncBroker } from "../../shared/api/queries";

const reason = (e: unknown) => (e instanceof ApiError ? e.message || "The sync was not accepted." : "Something went wrong. Nothing was saved.");

/** Fetch the broker's trades into the ledger. The sentence and the list of trades left out are the server's own words. */
export function SyncNow({ code, name }: { code: string; name: string }) {
  const sync = useSyncBroker();
  return (
    <div>
      <button type="button" className="btn" onClick={() => sync.mutate(code)} disabled={sync.isPending}>
        <ArrowsClockwise size={16} aria-hidden /> {sync.isPending ? `Reading ${name}…` : "Sync now"}
      </button>
      {sync.isError && <p role="alert" className="reason">{reason(sync.error)}</p>}
      {sync.data && (
        <div role="status" className="sync-result">
          <p>{sync.data.text}</p>
          {sync.data.notes.map((n) => <p key={n} className="strip-note">{n}</p>)}
          {sync.data.rejected.length > 0 && (
            <details>
              <summary>Why {sync.data.rejected_total === 1 ? "this trade was" : "these trades were"} not stored</summary>
              <ul>{sync.data.rejected.slice(0, 20).map((r) => <li key={r.row}>{r.message}</li>)}</ul>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
