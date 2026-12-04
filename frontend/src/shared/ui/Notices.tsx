import { Link } from "react-router-dom";

import { useImportStatus } from "../api/queries";
import { Pill } from "./bento";

/** Rejected rows are never silent: while any import row was rejected, the figures on this screen may be wrong. */
export function RejectedRowsWarning() {
  const status = useImportStatus();
  const warning = status.data?.warning;
  const gap = status.data?.gap_text;
  if (!warning && !gap) return null;
  return (
    <div className="notices">
      {warning && (
        <div className="notice" role="alert">
          <Pill tone="flag">Rejected rows</Pill>
          <strong>{warning}.</strong>
          <Link to={{ pathname: "/upload", hash: "previous" }}>See the upload results</Link>
        </div>
      )}
      {gap && (
        <div className="notice" role="note">
          <Pill tone="flag">Coverage gap</Pill>
          <details>
            <summary>View details</summary>
            <p>{gap}</p>
          </details>
          <Link to={{ pathname: "/upload", hash: "previous" }}>See what your uploads cover</Link>
        </div>
      )}
    </div>
  );
}

const CLOCK = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });

/** The last good fetch as HH:MM India time. A time of day, not a figure. */
export const clockTime = (at: number) => CLOCK.format(new Date(at));

/** A refresh failed but the last good figures are still on screen: say so instead of blanking or alarming. */
export function RefreshFailed({ at, onRetry }: { at: number; onRetry?: () => void }) {
  return (
    <div className="notice" role="status">
      <Pill tone="flag">Stale</Pill>
      <span>Couldn&apos;t refresh. Showing figures from {clockTime(at)}.</span>
      {onRetry && <button type="button" className="btn-link" onClick={onRetry}>Try again</button>}
    </div>
  );
}
