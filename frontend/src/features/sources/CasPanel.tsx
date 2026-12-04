import { useRef, useState } from "react";

import { ApiError } from "../../shared/api/errors";
import { useCas, useImportCas } from "../../shared/api/queries";
import { Pill } from "../../shared/ui/bento";
import { TermHint } from "../../shared/ui/TermHint";
import { ErrorState } from "../../shared/ui/States";

const reason = (e: unknown) => (e instanceof ApiError ? e.message || "That statement was not accepted." : "Something went wrong. Nothing was saved.");

/** Upload a CAMS, KFintech, NSDL or CDSL statement. The password unlocks the PDF once; the field is cleared as soon as it is sent. */
export function CasPanel() {
  const cas = useCas();
  const run = useImportCas();
  const [password, setPassword] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const chosen = file.current?.files?.[0];
    if (!chosen || !password) return;
    const typed = password;
    setPassword("");  // gone from the field before the request finishes
    run.mutate({ file: chosen, password: typed }, { onSettled: () => { if (file.current) file.current.value = ""; } });
  };
  const snap = cas.data?.snapshot;
  // Each statement-only holding once, even when it appears under more than one kind of account.
  const statementOnly = snap ? [...new Map(snap.holdings.filter((h) => !h.in_ledger).map((h) => [h.isin, h])).values()] : [];
  return (
    <section className="sec" aria-labelledby="h-cas">
      <h2 id="h-cas">CAS statement<span className="h-sub">As entered / CAS snapshot</span></h2>
      <div>
        <form onSubmit={submit} aria-label="Import a CAS statement">
          <p className="strip-note"><TermHint term="cas">What is a CAS?</TermHint> Uploading one helps you check for holdings outside your tradebooks. The password only unlocks the file. It is never stored or logged, and only the masked PAN is kept.</p>
          <p><label htmlFor="cas-file"><span className="k-label">Statement (PDF)</span></label><br /><input id="cas-file" ref={file} type="file" accept="application/pdf,.pdf" /></p>
          <p><label htmlFor="cas-password"><span className="k-label">Password</span></label><br />
            <input id="cas-password" type="password" autoComplete="off" spellCheck={false} value={password} maxLength={128} onChange={(e) => setPassword(e.target.value)} /></p>
          <p><button type="submit" className="btn" disabled={run.isPending || !password}>{run.isPending ? "Reading the statement…" : "Import statement"}</button></p>
        </form>
        {run.isError && <p role="alert" className="reason">{reason(run.error)}</p>}
        {cas.isError && <ErrorState error={cas.error} onRetry={() => void cas.refetch()} />}
        {cas.data && !snap && <p className="strip-note">{cas.data.empty_text}</p>}
        {snap && (
          <div aria-label="Latest CAS statement">
            <p>{snap.source_label}, {snap.period_display}. {snap.pan_masked ? `PAN ${snap.pan_masked}.` : "No PAN kept."}</p>
            <p className="strip-note">{snap.freshness_text}</p>
            <p className="strip-note">{snap.total_note}</p>
            {snap.warning_count > 0 && <p className="strip-note">{snap.warning_count} warning(s) were raised while reading it.</p>}
            <p>Not in your ledger: <strong>{snap.not_in_ledger_display}</strong></p>
            <dl className="cp-tiles" style={{ marginBottom: "var(--s-4)" }}>
              <div className="cp-tile"><dt className="k-label">On the statement</dt><dd><span className="stat-fig">{snap.holdings.length}</span></dd></div>
              <div className="cp-tile"><dt className="k-label">Also in your ledger</dt><dd><span className="stat-fig">{snap.overlap_count}</span></dd></div>
            </dl>
            {statementOnly.length > 0 && (
              <section aria-label="Not in your ledger">
                <h3 className="k-label" style={{ marginBottom: "var(--s-2)" }}>Not in your ledger, each holding once</h3>
                <ul className="chips" style={{ margin: "0 0 var(--s-4)", padding: 0, listStyle: "none" }}>
                  {statementOnly.map((h) => <li key={h.isin} className="chip" title={h.overlap_text}>{h.name}</li>)}
                </ul>
              </section>
            )}
            <table>
              <caption>Holdings on the statement</caption>
              <thead><tr><th scope="col">Holding</th><th scope="col">Kind</th><th scope="col" className="n">Quantity</th><th scope="col" className="n">Value</th><th scope="col">Ledger</th></tr></thead>
              <tbody>{snap.holdings.map((h) => (
                <tr key={`${h.kind}-${h.isin}`}>
                  <th scope="row">{h.name}<br /><small>{h.isin}</small></th><td>{h.kind}</td><td className="n">{h.quantity_display}</td><td className="n">{h.value_display}</td>
                  <td>{h.in_ledger ? <Pill tone="ok">In ledger</Pill> : <Pill tone="flag">Statement only</Pill>}<br /><small>{h.overlap_text}</small></td>
                </tr>))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
