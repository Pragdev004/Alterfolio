import { useRef, useState } from "react";

import { ApiError } from "../../shared/api/errors";
import { useCas, useImportCas } from "../../shared/api/queries";
import { StatusCode } from "../../shared/ui/StatusCode";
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
  return (
    <section className="sec" aria-labelledby="h-cas">
      <h2 id="h-cas">CAS statement<span className="h-sub">As entered / CAS snapshot</span></h2>
      <div>
        <form onSubmit={submit} aria-label="Import a CAS statement">
          <p className="strip-note">The password only unlocks the file. It is never stored or logged, and only the masked PAN is kept.</p>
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
            <table>
              <caption>Holdings on the statement</caption>
              <thead><tr><th scope="col">Holding</th><th scope="col">Kind</th><th scope="col" className="n">Quantity</th><th scope="col" className="n">Value</th><th scope="col">Ledger</th></tr></thead>
              <tbody>{snap.holdings.map((h) => (
                <tr key={`${h.kind}-${h.isin}`}>
                  <th scope="row">{h.name}<br /><small>{h.isin}</small></th><td>{h.kind}</td><td className="n">{h.quantity_display}</td><td className="n">{h.value_display}</td>
                  <td>{h.in_ledger ? <StatusCode hold>In ledger</StatusCode> : <StatusCode>Statement only</StatusCode>}<br /><small>{h.overlap_text}</small></td>
                </tr>))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
