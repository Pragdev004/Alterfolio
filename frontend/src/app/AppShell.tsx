import { CaretLeft, CaretRight, Keyboard, MagnifyingGlass, Plus, ShieldCheck, Sparkle, SquaresFour, UploadSimple, Vault, type Icon } from "@phosphor-icons/react";
import { useCallback, useMemo, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { CopilotDrawer } from "../features/copilot/CopilotDrawer";
import { useAccountSync } from "./useAccountSync";
import { ProfileDrawer } from "../features/profile/ProfileDrawer";
import { LogTradeButton, LogTradeDialog } from "../features/trade/LogTradeDialog";
import { CopilotContext, type CopilotPreset } from "./copilotContext";
import { ProfilePill, ThemeToggle } from "./HeaderControls";
import { LogTradeContext } from "./logTradeContext";
import { ReconnectBanner } from "../features/connect/ReconnectBanner";
import { useLiveLedger } from "../features/connect/useLiveLedger";
import { NoticeBar } from "./NoticeBar";
import { OrientationStrip } from "./OrientationStrip";
import { useGShortcutsSetting, useSidebarCollapsed } from "./preferences";
import { motionIsReduced, useApplyPreferences, useProfile } from "./profile";
import { TrustPills } from "./TrustPills";
import { useGChords } from "./useGChords";
import { useHashScroll } from "./useHashScroll";
import { useScrollReveal, useScrolled } from "./useScrollReveal";

/** Four destinations, each named in everyday words with a one-line hint. Existing URLs are unchanged: each destination groups the screens that
 * already existed (`/audit` opens the same screen as `/holdings`). */
const DESTINATIONS: { label: string; hint: string; to: string; paths: string[]; icon: Icon; tabs: readonly (readonly [string, string])[] }[] = [
  { label: "Overview", hint: "Your money snapshot", to: "/overview", paths: ["/overview"], icon: SquaresFour, tabs: [] },
  { label: "Holdings & Habits", hint: "What you own and how you trade", to: "/holdings", paths: ["/holdings", "/audit", "/trips", "/costs"], icon: ShieldCheck,
    tabs: [["/holdings", "Holdings"], ["/trips", "Trips"], ["/costs", "Costs"]] },
  { label: "Statements & Privacy", hint: "CAS sync and PAN vault", to: "/sources", paths: ["/sources"], icon: Vault, tabs: [] },
  { label: "Add Trades", hint: "Log a trade or upload a CSV", to: "/upload", paths: ["/upload"], icon: UploadSimple, tabs: [] },
];

const inPaths = (pathname: string, paths: string[]) => paths.some((p) => pathname === p || pathname.startsWith(`${p}/`));

export function AppShell() {
  const [shortcuts, setShortcuts] = useGShortcutsSetting();
  useGChords(shortcuts);
  const { search, pathname } = useLocation();
  const navigate = useNavigate();
  const [profile] = useProfile();
  useApplyPreferences(profile);
  useAccountSync();
  useLiveLedger();
  const [collapsed, setCollapsed] = useSidebarCollapsed();
  const [copilot, setCopilotRaw] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [logTrade, setLogTrade] = useState(false);
  // The two slide-overs share the right edge, so opening one closes the other.
  const setCopilot = (open: boolean | ((v: boolean) => boolean)) => { setCopilotRaw(open); setProfileOpen(false); };
  const [preset, setPreset] = useState<CopilotPreset | null>(null);
  const [query, setQuery] = useState("");
  const api = useMemo(() => ({ open: (p: Omit<CopilotPreset, "nonce">) => { setPreset((cur) => ({ ...p, nonce: (cur?.nonce ?? 0) + 1 })); setCopilotRaw(true); setProfileOpen(false); } }), []);
  const logApi = useMemo(() => ({ open: () => setLogTrade(true) }), []);
  const closeCopilot = useCallback(() => setCopilotRaw(false), []);
  const closeProfile = useCallback(() => setProfileOpen(false), []);
  const closeLog = useCallback(() => setLogTrade(false), []);
  const here = DESTINATIONS.find((d) => inPaths(pathname, d.paths));
  const title = here?.label ?? (pathname.startsWith("/ask") ? "Ask" : "Alterfolio");
  const [sentinel, scrolled] = useScrolled();
  useScrollReveal(motionIsReduced(profile), here?.to ?? pathname);
  useHashScroll(motionIsReduced(profile));
  const find = (e: FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    navigate({ pathname: "/holdings", search: q ? `?q=${encodeURIComponent(q)}` : "" });
  };
  return (
    <CopilotContext.Provider value={api}>
     <LogTradeContext.Provider value={logApi}>
      <a className="skip" href="#main">Skip to main content</a>
      <div className="scroll-progress" aria-hidden="true" />
      <div className={collapsed ? "app rail-collapsed" : "app"}>
        <nav className="rail" aria-label="Screens">
          <div className="rail-top">
            <Link to="/overview" className="mark" aria-label="Alterfolio home"><span className="mark-a" /><span className="mark-b" /></Link>
            <span className="brand-name">Alterfolio</span>
            <button type="button" className="icon-btn rail-collapse" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={() => setCollapsed(!collapsed)}>
              {collapsed ? <CaretRight size={16} aria-hidden /> : <CaretLeft size={16} aria-hidden />}
            </button>
          </div>
          <button type="button" className="rail-cta" data-tip="Log trade" onClick={logApi.open}>
            <Plus size={18} weight="bold" aria-hidden />
            <span className="rail-text">Log trade</span>
          </button>
          <ul>
            {DESTINATIONS.map((d) => {
              const Ico = d.icon;
              const active = here === d;
              return (
                <li key={d.to}>
                  <Link to={{ pathname: d.to, search }} aria-label={d.label} aria-current={active ? "page" : undefined} className={active ? "rail-link active" : "rail-link"} data-tip={d.label}>
                    <Ico size={22} weight={active ? "fill" : "regular"} aria-hidden />
                    <span className="rail-text">
                      <span className="rail-label">{d.label}</span>
                      <span className="rail-hint" aria-hidden="true">{d.hint}</span>
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
          <div className="rail-foot">
            <label className="rail-link rail-pref" data-tip="Keyboard shortcuts: g then o, h, t, c, s, u or a">
              <Keyboard size={22} weight={shortcuts ? "fill" : "regular"} aria-hidden />
              <input type="checkbox" className="sr-only" checked={shortcuts} onChange={(e) => setShortcuts(e.target.checked)} />
              <span className="sr-only">Keyboard shortcuts (g then o, h, t, c, s, u or a)</span>
              <span className="rail-text" aria-hidden="true"><span className="rail-label">Keyboard shortcuts</span><span className="rail-hint">{shortcuts ? "On" : "Off"}</span></span>
            </label>
            <button type="button" className={copilot ? "rail-link active" : "rail-link"} data-tip="Ask About Your Numbers" aria-label="Ask About Your Numbers" aria-expanded={copilot} aria-controls="copilot" onClick={() => setCopilot((v) => !v)}>
              <Sparkle size={22} weight={copilot ? "fill" : "regular"} aria-hidden />
              <span className="rail-text" aria-hidden="true"><span className="rail-label">Ask About Your Numbers</span><span className="rail-hint">Plain-English answers</span></span>
            </button>
          </div>
        </nav>
        <div className="content">
          <div ref={sentinel} className="top-sentinel" aria-hidden="true" />
          <header className={scrolled ? "topbar scrolled" : "topbar"}>
            <p className="page-title" aria-hidden="true">{title}</p>
            <form className="search" role="search" aria-label="Search holdings and checks" onSubmit={find}>
              <MagnifyingGlass size={18} aria-hidden />
              <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search ISIN, symbol, or audit check..." aria-label="Search ISIN, symbol, or audit check" />
            </form>
            <TrustPills />
            <div className="top-actions">
              <span className="top-log"><LogTradeButton compact /></span>
              <ThemeToggle />
              <ProfilePill open={profileOpen} onClick={() => { setProfileOpen((v) => !v); setCopilotRaw(false); }} />
            </div>
          </header>
          <NoticeBar />
          <ReconnectBanner />
          {pathname !== "/overview" && <OrientationStrip />}
          {here && here.tabs.length > 0 && (
            <nav className="subnav" aria-label={`${here.label} sections`}>
              {here.tabs.map(([to, label]) => <NavLink key={to} to={{ pathname: to, search }}>{label}</NavLink>)}
            </nav>
          )}
          <main id="main" tabIndex={-1}>
            <div key={here?.to ?? pathname} className="page"><Outlet /></div>
          </main>
          <footer><span>Educational, not financial advice. Nothing here predicts future returns.</span></footer>
        </div>
        {copilot && (
          <CopilotDrawer key={preset?.nonce ?? 0} preset={preset} onClose={closeCopilot} />
        )}
        {profileOpen && <ProfileDrawer onClose={closeProfile} />}
        {logTrade && <LogTradeDialog onClose={closeLog} />}
      </div>
     </LogTradeContext.Provider>
    </CopilotContext.Provider>
  );
}
