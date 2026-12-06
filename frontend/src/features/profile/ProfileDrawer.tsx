import { LockKey, X } from "@phosphor-icons/react";
import { useMutationState } from "@tanstack/react-query";
import { useRef } from "react";
import { Link, useNavigate } from "react-router-dom";

import { benchmarkDisplay } from "../../app/TrustPills";
import { displayName, initialsOf, LANDINGS, resetProfile, setProfile, useProfile, type Landing, type ThemePref } from "../../app/profile";
import { useLogout, useMe } from "../../shared/api/auth";
import { useCharges, useFundamentalsAudit, useSources } from "../../shared/api/queries";
import { Pill } from "../../shared/ui/bento";
import { slideOut, useExit, type Leave } from "../../shared/ui/exitMotion";
import { useDialog } from "../../shared/ui/useDialog";

const leave = (el: HTMLElement): Leave[] => [[el, slideOut]];
const THEME_LABELS: [ThemePref, string][] = [["dark", "Dark"], ["light", "Light"], ["system", "System"]];

/** Profile and preferences as a slide-over. Every change applies at once (top bar, greeting, theme) and is kept in this browser only.
 * The trust summary is read-only: rates, benchmark and a masked PAN, never a full PAN and never a CAS password. */
export function ProfileDrawer({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLElement>(null);
  const close = useExit(ref, onClose, leave);
  useDialog(ref, close);
  const [p] = useProfile();
  const charges = useCharges();
  const audit = useFundamentalsAudit();
  const sources = useSources();
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const account = me.data?.account ?? null;
  const last = useMutationState({ filters: { mutationKey: ["auth", "profile"] }, select: (m) => m.state.status }).at(-1);
  const saveStatus = last === "pending" ? "Saving to your account…" : last === "success" ? "Saved to your account." : last === "error" ? "Could not save to your account. Your change is kept in this browser." : "";
  const signOut = () => logout.mutate(undefined, { onSuccess: () => { resetProfile(); navigate("/", { replace: true }); } });
  const gsec = benchmarkDisplay(audit.data);
  const masked = [...new Set((sources.data ?? []).flatMap((s) => (s.pan_masked ? [s.pan_masked] : [])))];
  return (
    <aside ref={ref} id="profile" className="drawer profile" role="dialog" aria-label="Profile and preferences">
      <header className="modal-head">
        <h2>Profile and preferences</h2>
        <button type="button" className="icon-btn" aria-label="Close profile panel" onClick={close}><X size={18} aria-hidden /></button>
      </header>

      <div className="profile-card">
        <span className="avatar big" aria-hidden="true">{initialsOf(p)}</span>
        <div><p className="profile-name">{displayName(p)}</p><p className="bento-note">{p.label.trim() || "Individual investor, NSE and BSE"}</p></div>
      </div>

      <p className="bento-note account-row">
        {account ? <>Signed in as <strong>{account.masked_identifier}</strong>. <button type="button" className="btn-link" onClick={signOut}>Sign out</button></>
          : <>Using Alterfolio on this device only. <Link to="/login" className="btn-link">Sign in with a code</Link></>}
      </p>
      {logout.isError && <p role="alert" className="auth-problem">Could not sign out. Check the connection and try again.</p>}
      {account && <p className="bento-note" role="status">{saveStatus}</p>}

      <form className="profile-form" onSubmit={(e) => e.preventDefault()} aria-label="Preferences">
        <div className="field"><label htmlFor="pf-name">Display name</label>
          <input id="pf-name" value={p.name} maxLength={40} placeholder="Investor" onChange={(e) => setProfile({ name: e.target.value })} /></div>
        <div className="field"><label htmlFor="pf-label">Investor label</label>
          <input id="pf-label" value={p.label} maxLength={60} placeholder="Individual investor, NSE and BSE" onChange={(e) => setProfile({ label: e.target.value })} /></div>
        <div className="field"><label htmlFor="pf-initials">Avatar initials</label>
          <input id="pf-initials" value={p.initials} maxLength={2} placeholder={initialsOf({ ...p, initials: "" })} onChange={(e) => setProfile({ initials: e.target.value })} />
          <small className="hint">Up to two letters. Empty uses the first letters of your name.</small></div>

        <fieldset className="field"><legend>Theme</legend>
          <div className="seg-row" role="radiogroup" aria-label="Theme">
            {THEME_LABELS.map(([v, label]) => (
              <label key={v} className={p.theme === v ? "seg on" : "seg"}><input type="radio" name="theme" value={v} checked={p.theme === v} onChange={() => setProfile({ theme: v })} />{label}</label>
            ))}
          </div>
        </fieldset>
        <label className="check"><input type="checkbox" checked={p.reducedMotion} onChange={(e) => setProfile({ reducedMotion: e.target.checked })} />
          <span>Reduce motion<small className="hint">Turns off reveals, transitions and chart animation. Your system setting is always respected too.</small></span></label>
        <div className="field"><label htmlFor="pf-landing">Open the app on</label>
          <select id="pf-landing" value={p.landing} onChange={(e) => setProfile({ landing: e.target.value as Landing })}>
            {LANDINGS.map((l) => <option key={l.path} value={l.path}>{l.label}</option>)}
          </select></div>
        <p><button type="button" className="btn-link" onClick={resetProfile}>Reset preferences</button></p>
      </form>

      <section className="trust-summary" aria-label="Trust summary">
        <h3><LockKey size={16} aria-hidden /> Trust summary</h3>
        <dl className="rows-dl">
          <div><dt>Statutory rates</dt><dd>{charges.data?.confidence === "VERIFIED_RATES" ? <Pill tone="ok">Verified {charges.data.rates_verified_on}</Pill> : charges.data?.confidence === "UNVERIFIED_RATES" ? <Pill tone="flag">Not verified</Pill> : <Pill tone="muted">No rates file</Pill>}</dd></div>
          <div><dt>10Y G-Sec benchmark</dt><dd>{gsec ?? audit.data?.benchmark_text ?? <span className="na">Unavailable</span>}</dd></div>
          <div><dt>PAN</dt><dd>{masked.length > 0 ? <>Masked only: {masked.join(", ")}</> : "None given. A PAN is only ever stored masked."}</dd></div>
          <div><dt>CAS password</dt><dd>Used once to open a statement. Never stored or logged.</dd></div>
        </dl>
      </section>
      <p className="bento-note">{account ? "Preferences are saved to your account on this server and kept in this browser." : "Preferences live in this browser only. Nothing on this panel is sent to the server."}</p>
    </aside>
  );
}
