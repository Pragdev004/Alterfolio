import { Link } from "react-router-dom";

import type { BrokerOut } from "../../shared/api/types";

/** For a broker whose API only returns today's trades: the server's own words on how to get older ones, a link to the broker's page and one to Upload.
 * Nothing logs in to that page for you. */
export function HistoryStep({ broker }: { broker: BrokerOut }) {
  if (!broker.history_text) return null;
  return (
    <div className="history-step" role="note" aria-label={`Your older ${broker.name} trades`}>
      <p className="strip-note">{broker.history_text}</p>
      <p>
        {broker.history_url && <a className="btn-link" href={broker.history_url} target="_blank" rel="noopener noreferrer">Open the {broker.name.split(" ")[0]} tradebook page</a>}
        {broker.history_url && " · "}
        <Link className="btn-link" to="/upload">Go to Upload</Link>
      </p>
    </div>
  );
}
