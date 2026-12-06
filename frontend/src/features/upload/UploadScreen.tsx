import { useEffect, useRef, useState } from "react";
import { UploadSimple } from "@phosphor-icons/react";
import { Link } from "react-router-dom";

import { useImportStatus, useImportTradebook } from "../../shared/api/queries";
import type { ImportResult } from "../../shared/api/types";
import { Pill } from "../../shared/ui/bento";
import { ConnectBrokerButton } from "../connect/BrokerPanel";
import { StatusCode } from "../../shared/ui/StatusCode";
import { ErrorState } from "../../shared/ui/States";

const MAX_BYTES = 2 * 1024 * 1024; // the server enforces the same limit while streaming

function UnmatchedNote({ count }: { count: number }) {
  return (
    <div className="state" role="note">
      <h2>{count === 1 ? "A sell in your tradebooks has no earlier buy yet." : "Some sells in your tradebooks have no earlier buy yet."}</h2>
      <p>
        They were kept, not rejected. Their cost is unknown, so the trips and figures that depend on them are left out, and nothing is
        guessed. Your holdings never go below zero.
      </p>
      <p>Upload the older tradebook, in any order, and they are matched automatically.</p>
    </div>
  );
}

function Summary({ result }: { result: ImportResult }) {
  return (
    <section className="sec" aria-labelledby="h-result">
      <h2 id="h-result">Import result<span className="h-sub">{result.file_name}</span></h2>
      <div>
        <table role="table">
          <caption>What happened to each row in the file</caption>
          <tbody role="rowgroup">
            <tr role="row"><th role="rowheader" scope="row">Rows in the file</th><td role="cell" className="n">{result.total_rows}</td></tr>
            <tr role="row"><th role="rowheader" scope="row">Imported</th><td role="cell" className="n">{result.imported}</td></tr>
            <tr role="row"><th role="rowheader" scope="row">Already imported</th><td role="cell" className="n">{result.duplicates}</td></tr>
            <tr role="row"><th role="rowheader" scope="row">Rejected</th><td role="cell" className="n">{result.rejected_total}</td></tr>
            <tr role="row"><th role="rowheader" scope="row">Sells with no earlier buy yet</th><td role="cell" className="n">{result.unmatched_sells}</td></tr>
          </tbody>
        </table>
        {result.unmatched_sells > 0 && <UnmatchedNote count={result.unmatched_sells} />}
        {result.rejected.length > 0 && (
          <table role="table" style={{ marginTop: "var(--s-5)" }}>
            <caption>
              Rejected rows{result.rejected_text ? `: ${result.rejected_text}` : ""}
            </caption>
            <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col" className="n">Line</th><th role="columnheader" scope="col">Code</th><th role="columnheader" scope="col">Message</th></tr></thead>
            <tbody role="rowgroup">
              {result.rejected.map((r) => (
                <tr role="row" key={`${r.row}-${r.code}`}>
                  <td role="cell" className="n">{r.row}</td>
                  <td role="cell"><StatusCode hold>{r.code}</StatusCode></td>
                  <td role="cell" className="reason">{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p style={{ marginTop: "var(--s-5)" }}>
          <Link to="/trips">See your trips</Link> · <Link to="/holdings">See your holdings</Link>
        </p>
      </div>
      <aside className="margin" aria-label="Notes on this import">
        <h3>Read with care</h3>
        <ul>
          <li>{result.fees_taxes_provided ? "Fees and taxes were provided in this file." : "Charges are unknown, not zero: this file has no fees or taxes, so none are assumed."}</li>
        </ul>
      </aside>
    </section>
  );
}

/** Past uploads, from the ledger's own record. Rejected rows are counted, not stored, so their list exists only at upload time. */
function PreviousUploads() {
  const status = useImportStatus();
  const batches = status.data?.batches ?? [];
  if (batches.length === 0) return null;
  return (
    <section className="sec" id="previous" aria-labelledby="h-previous">
      <h2 id="h-previous">Previous uploads<span className="h-sub">{status.data?.warning ?? "No rows were rejected."}</span></h2>
      <table role="table">
        <caption>
          Newest first. The rows that were rejected are listed only in the result shown right after an upload. Rows rejected by an
          older version of the importer were not stored: upload the original file again to recover them.
        </caption>
        <thead role="rowgroup">
          <tr role="row">
            <th role="columnheader" scope="col">File</th><th role="columnheader" scope="col">Uploaded</th><th role="columnheader" scope="col" className="n">Rows</th>
            <th role="columnheader" scope="col" className="n">Imported</th><th role="columnheader" scope="col" className="n">Already imported</th><th role="columnheader" scope="col" className="n">Rejected</th><th role="columnheader" scope="col">Status</th>
          </tr>
        </thead>
        <tbody role="rowgroup">
          {batches.map((b) => (
            <tr role="row" key={b.import_batch_id}>
              <th role="rowheader" scope="row">{b.file_name}</th>
              <td role="cell" className="cell">{b.created_at_display}</td>
              <td role="cell" className="n cell">{b.total_rows}</td>
              <td role="cell" className="n cell">{b.imported}</td>
              <td role="cell" className="n cell">{b.duplicates}</td>
              <td role="cell" className="n val">{b.rejected_total}{b.superseded && b.rejected_total > 0 ? " (replaced by a newer upload of this file)" : ""}</td>
              <td role="cell" className="cell">
                <span className="pill-row">
                  <Pill tone="ok">Imported</Pill>
                  {b.duplicates > 0 && <Pill tone="info">Duplicates skipped</Pill>}
                  {b.rejected_total > 0 && <Pill tone="flag">Rejected</Pill>}
                </span>
              </td>
              <td role="cell" className="m-line">{b.created_at_display}<span className="sep">·</span>{b.imported} imported<span className="sep">·</span>{b.duplicates} already imported<span className="sep">·</span>{b.rejected_total} rejected</td>
            </tr>
          ))}
        </tbody>
      </table>
      {(status.data?.coverage ?? []).length > 0 && (
        <p className="strip-note">
          Your uploads cover {(status.data?.coverage ?? []).map((c) => `${c.from_display} to ${c.to_display}`).join("; ")}.
        </p>
      )}
      {(status.data?.gaps ?? []).length > 0 && (
        <details className="accordion">
          <summary>{(status.data?.gaps ?? []).length} coverage {(status.data?.gaps ?? []).length === 1 ? "gap" : "gaps"}: date ranges no upload covers</summary>
          <ul>{(status.data?.gaps ?? []).map((g) => <li key={g.from_date}>{g.text}</li>)}</ul>
        </details>
      )}
    </section>
  );
}

export function UploadScreen() {
  const [file, setFile] = useState<File | null>(null);
  const [tooBig, setTooBig] = useState(false);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const upload = useImportTradebook();
  useEffect(() => { document.title = "Upload · Alterfolio"; }, []);

  const choose = (picked: File | null) => {
    upload.reset();
    setTooBig(picked !== null && picked.size > MAX_BYTES);
    setFile(picked);
  };
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (file && !tooBig) upload.mutate(file);
  };

  return (
    <>
      <div className="title"><h1>Upload</h1><span className="sub">Add a Zerodha tradebook CSV</span></div>
      <p className="lede"><strong>Upload your tradebooks in any order.</strong> Anything that cannot be matched yet is kept and flagged.</p>
      <p className="strip-note">Prefer not to upload a file? <ConnectBrokerButton>Connect a broker instead</ConnectBrokerButton></p>

      <form onSubmit={submit} aria-label="Upload a tradebook" className="bento-card" style={{ marginBottom: "var(--s-4)" }}>
        <div className={over ? "dropzone over" : "dropzone"} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); if (!upload.isPending) choose(e.dataTransfer.files[0] ?? null); }}>
          <UploadSimple size={36} className="dz-ico" aria-hidden />
          <p className="dz-title">Drop your Zerodha tradebook CSV here</p>
          <p className="bento-note">Up to 2 MiB and 5,000 rows per file. Old and new files can be uploaded in any order.</p>
          <label htmlFor="tradebook" className="btn" style={{ cursor: "pointer" }}>Choose file</label>
          <input id="tradebook" aria-label="Tradebook CSV" ref={input} type="file" accept=".csv,text/csv" disabled={upload.isPending} onChange={(e) => choose(e.target.files?.[0] ?? null)} />
        </div>
        {file && <p className="strip-note">Selected: {file.name} · {file.size} bytes</p>}
        {tooBig && <p role="alert">This file is larger than 2 MiB, which is the most the server accepts. Split it by period and upload the parts one at a time.</p>}
        <p style={{ marginTop: "var(--s-4)" }}>
          <button type="submit" className="btn" disabled={!file || tooBig || upload.isPending}>{upload.isPending ? "Importing…" : "Import tradebook"}</button>
        </p>
      </form>
      {upload.isPending && <p role="status" className="strip-note">Importing…</p>}

      {upload.isError && (
        <ErrorState error={upload.error} onRetry={() => file && upload.mutate(file)} />
      )}
      {upload.isSuccess && <Summary result={upload.data} />}
      <PreviousUploads />
    </>
  );
}
