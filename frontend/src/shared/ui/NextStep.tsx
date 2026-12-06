import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** The one thing to do about a gap, placed beside the server's own reason. The reason is never rewritten; this only adds the action. */
export function NextStep({ retry, to, children }: { retry?: () => void; to?: string; children: ReactNode }) {
  if (retry) return <button type="button" className="btn-link" onClick={retry}>{children}</button>;
  return <Link className="btn-link" to={to ?? "/overview"}>{children}</Link>;
}
