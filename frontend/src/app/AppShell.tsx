import { useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { CopilotDrawer } from "../features/copilot/CopilotDrawer";
import { CopilotContext, type CopilotPreset } from "./copilotContext";
import { useGShortcutsSetting } from "./preferences";
import { useGChords } from "./useGChords";

/** Three destinations (spec 018 S6). Existing URLs are unchanged: each destination groups the screens that already existed. */
const DESTINATIONS = [
  { label: "Overview", to: "/overview", paths: ["/overview"], sub: [] as readonly (readonly [string, string])[] },
  { label: "Audit & Holdings", to: "/holdings", paths: ["/holdings", "/trips", "/costs"], sub: [["/holdings", "Holdings"], ["/trips", "Trips"], ["/costs", "Costs"]] as const },
  { label: "Sources & PAN Vault", to: "/sources", paths: ["/sources", "/upload"], sub: [["/sources", "Sources"], ["/upload", "Upload"]] as const },
];

export function AppShell() {
  const [shortcuts, setShortcuts] = useGShortcutsSetting();
  useGChords(shortcuts);
  const { search, pathname } = useLocation();
  const [copilot, setCopilot] = useState(false);
  const [preset, setPreset] = useState<CopilotPreset | null>(null);
  const api = useMemo(() => ({ open: (p: Omit<CopilotPreset, "nonce">) => { setPreset((cur) => ({ ...p, nonce: (cur?.nonce ?? 0) + 1 })); setCopilot(true); } }), []);
  const here = DESTINATIONS.find((d) => d.paths.some((p) => pathname === p || pathname.startsWith(`${p}/`)));
  return (
    <CopilotContext.Provider value={api}>
      <a className="skip" href="#main">Skip to main content</a>
      <div className="shell">
        <nav className="rail" aria-label="Screens">
          <div className="rail-in">
            <p className="brand">Alterfolio</p>
            <ul>
              {DESTINATIONS.map((d) => (
                <li key={d.to}>
                  <Link to={{ pathname: d.to, search }} aria-current={here === d ? "page" : undefined} className={here === d ? "active" : undefined}>{d.label}</Link>
                </li>
              ))}
            </ul>
            <button type="button" className="btn-link copilot-toggle" aria-expanded={copilot} aria-controls="copilot" onClick={() => setCopilot((v) => !v)}>
              {copilot ? "Close Copilot" : "Open Copilot"}
            </button>
            <label className="pref">
              <input type="checkbox" checked={shortcuts} onChange={(e) => setShortcuts(e.target.checked)} />
              <span>Keyboard shortcuts<small>g then o, h, t, c, s, u or a</small></span>
            </label>
          </div>
        </nav>
        <div className="content">
          {here && here.sub.length > 0 && (
            <nav className="subnav" aria-label={`${here.label} sections`}>
              {here.sub.map(([to, label]) => <NavLink key={to} to={{ pathname: to, search }}>{label}</NavLink>)}
            </nav>
          )}
          <main id="main" tabIndex={-1}>
            <Outlet />
          </main>
          <footer><span>Educational, not financial advice. Nothing here predicts future returns.</span></footer>
        </div>
        {copilot && (
          <aside id="copilot" className="drawer" aria-label="Copilot">
            <CopilotDrawer key={preset?.nonce ?? 0} preset={preset} />
          </aside>
        )}
      </div>
    </CopilotContext.Provider>
  );
}
