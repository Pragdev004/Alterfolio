import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { ThemeToggle } from "./HeaderControls";
import { useApplyPreferences, useProfile } from "./profile";

/** The frame for the pages a visitor sees before (or without) the app: the landing page and sign-in. It applies the saved theme and
 * motion choice like the app does, but carries no navigation, no data and no account state of its own. */
export function PublicShell({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  const [profile] = useProfile();
  useApplyPreferences(profile);
  return (
    <div className="pub">
      <a className="skip" href="#main">Skip to content</a>
      <header className="pub-header">
        <Link to="/" className="pub-brand" aria-label="Alterfolio home">Alterfolio</Link>
        <div className="pub-actions">
          {actions}
          <ThemeToggle />
        </div>
      </header>
      <main id="main" className="pub-main" tabIndex={-1}>{children}</main>
      <footer className="pub-footer">
        <p>Educational, not financial advice. Alterfolio makes no claim about future returns.</p>
      </footer>
    </div>
  );
}
