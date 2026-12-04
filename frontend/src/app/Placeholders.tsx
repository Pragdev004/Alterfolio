import { Compass } from "@phosphor-icons/react";
import { Link } from "react-router-dom";

export function NotFound() {
  return (
    <div className="state state-hero">
      <Compass className="state-ico" size={28} aria-hidden />
      <h2>There is nothing at this address.</h2>
      <p>The link may be mistyped or may have moved. Your ledger is untouched.</p>
      <p><Link className="btn" to="/overview">Go to Overview</Link> <Link className="card-link" to="/upload">Add trades</Link></p>
    </div>
  );
}
