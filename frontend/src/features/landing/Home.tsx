import { Navigate } from "react-router-dom";

import { useMe } from "../../shared/api/auth";
import { LandingPage } from "./LandingPage";

/** `/`: the landing page for a visitor, the chosen view for a signed-in user. While the server is still being asked it shows an empty
 * page, so a signed-in user never sees the landing page flash. An unreachable server counts as signed out. */
export function Home() {
  const me = useMe();
  if (me.isPending) return <main className="pub-main" aria-busy="true" />;
  if (me.data?.signed_in && me.data.account) return <Navigate to={me.data.account.default_landing_view} replace />;
  return <LandingPage />;
}
