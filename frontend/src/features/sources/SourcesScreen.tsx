import { LockKey } from "@phosphor-icons/react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError } from "../../shared/api/errors";
import { useAddBalance, useCreateProfile, useCreateSource, useSources } from "../../shared/api/queries";
import type { SourceOut, SourceProfile } from "../../shared/api/types";
import { Pill } from "../../shared/ui/bento";
import { Unavailable } from "../../shared/ui/Figure";
import { StatusCode } from "../../shared/ui/StatusCode";
import { EmptyState, ErrorState, Skeleton } from "../../shared/ui/States";
import { BrokerPanel } from "../connect/BrokerPanel";
import { CasPanel } from "./CasPanel";

const KINDS = [["BROKER", "Broker"], ["DEMAT", "Demat"], ["BANK", "Bank or cash"], ["LOAN", "Loan"], ["CREDIT", "Credit card"]] as const;

const message = (e: unknown) => (e instanceof ApiError ? e.message || "That was not accepted." : "Something went wrong. Nothing was saved.");

function AddProfile() {
  const create = useCreateProfile();
  const [label, setLabel] = useState("");
  const [pan, setPan] = useState("");
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    create.mutate({ label, pan: pan.trim() || null }, { onSuccess: () => { setLabel(""); setPan(""); } });
  };
  return (
    <form onSubmit={submit} aria-label="Add a profile">
      <h3>Add a profile</h3>
      <p><label htmlFor="p-label"><span className="k-label">Name</span></label><br /><input id="p-label" value={label} onChange={(e) => setLabel(e.target.value)} maxLength={80} required /></p>
      <p>
        <label htmlFor="p-pan"><span className="k-label">PAN (optional)</span></label><br />
        <input id="p-pan" type="password" autoComplete="off" spellCheck={false} value={pan} onChange={(e) => setPan(e.target.value)} maxLength={20} />
        <span className="strip-note"> Only the masked form (like XXXXX1234E) is kept. The full PAN is never stored, logged or shown again.</span>
      </p>
      <p><button type="submit" className="btn" disabled={create.isPending || !label.trim()}>Add profile</button></p>
      {create.isError && <p role="alert" className="reason">{message(create.error)}</p>}
    </form>
  );
}

function AddSource({ profiles }: { profiles: SourceProfile[] }) {
  const create = useCreateSource();
  const [profileId, setProfileId] = useState("");
  const [kind, setKind] = useState("BANK");
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const chosen = profileId || profiles[0]?.id || "";
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    create.mutate({ profile_id: chosen, kind, name, broker_code: kind === "BROKER" && code.trim() ? code.trim() : null }, { onSuccess: () => { setName(""); setCode(""); } });
  };
  return (
    <form onSubmit={submit} aria-label="Add a source">
      <h3>Add a source</h3>
      <p><label htmlFor="s-profile"><span className="k-label">Profile</span></label><br />
        <select id="s-profile" value={chosen} onChange={(e) => setProfileId(e.target.value)}>
          {profiles.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select></p>
      <p><label htmlFor="s-kind"><span className="k-label">Kind</span></label><br />
        <select id="s-kind" value={kind} onChange={(e) => setKind(e.target.value)}>
          {KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select></p>
      <p><label htmlFor="s-name"><span className="k-label">Name</span></label><br /><input id="s-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required /></p>
      {kind === "BROKER" && (
        <p><label htmlFor="s-code"><span className="k-label">Broker code (optional)</span></label><br /><input id="s-code" value={code} onChange={(e) => setCode(e.target.value)} maxLength={20} placeholder="ZERODHA" />
          <span className="strip-note"> With a code, status follows your newest tradebook upload.</span></p>
      )}
      <p><button type="submit" className="btn" disabled={create.isPending || !chosen || !name.trim()}>Add source</button></p>
      {create.isError && <p role="alert" className="reason">{message(create.error)}</p>}
    </form>
  );
}

function AddBalance({ source }: { source: SourceOut }) {
  const add = useAddBalance();
  const [asOf, setAsOf] = useState("");
  const [amount, setAmount] = useState("");
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    add.mutate({ sourceId: source.id, as_of: asOf, amount: amount.trim() }, { onSuccess: () => setAmount("") });
  };
  return (
    <form onSubmit={submit} aria-label={`Enter a balance for ${source.name}`} className="inline-form">
      <label><span className="k-label">Date</span> <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} required /></label>{" "}
      <label><span className="k-label">Amount (₹)</span> <input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required /></label>{" "}
      <button type="submit" className="btn" disabled={add.isPending || !asOf || !amount.trim()}>Save balance</button>
      {add.isError && <span role="alert" className="reason"> {message(add.error)}</span>}
    </form>
  );
}

function SourceRow({ s }: { s: SourceOut }) {
  const typed = s.kind !== "BROKER" || !s.broker_code;
  return (
    <tr role="row">
      <th role="rowheader" scope="row">{s.name}</th>
      <td role="cell">{s.kind.toLowerCase()} · {s.side.toLowerCase()}</td>
      <td role="cell"><StatusCode hold={s.status !== "CURRENT"}>{s.status.replaceAll("_", " ")}</StatusCode> <span className="reason">{s.status_text}</span></td>
      <td role="cell" className="n">{s.balance === null ? <Unavailable /> : <span className="fig">{s.balance_display}</span>}</td>
      <td role="cell" className="reason">{s.basis_text}{s.last_updated_at ? ` Updated ${s.last_updated_at_display}.` : ""}</td>
      <td role="cell">{typed && <AddBalance source={s} />}</td>
    </tr>
  );
}

export function SourcesScreen() {
  const sources = useSources();
  useEffect(() => { document.title = "Sources and PAN vault · Alterfolio"; }, []);
  const profiles = sources.data ?? [];
  const maskedPans = [...new Set(profiles.flatMap((p) => (p.pan_masked ? [p.pan_masked] : [])))];
  return (
    <>
      <div className="title"><h1>Sources &amp; PAN vault</h1><span className="sub">The accounts you want counted</span></div>
      <p className="lede">
        No public service can list your accounts, so you add them here. Balances are what you type, shown with their date and never
        guessed. Trades come from <Link to="/upload">uploaded tradebooks</Link>. Only the masked PAN is kept.
      </p>
      <div className="privacy" role="note" aria-label="Privacy">
        <LockKey size={20} aria-hidden />
        <strong>Ephemeral password</strong>
        <span>A CAS password unlocks the file once and is never stored or logged.</span>
        <Pill tone="ok">{maskedPans.length > 0 ? `Masked PAN only: ${maskedPans.join(", ")}` : "Masked PAN only, in the form XXXXX1234E"}</Pill>
      </div>
      {sources.isPending && <Skeleton label="Fetching your sources" rows={3} />}
      {sources.isError && <ErrorState error={sources.error} onRetry={() => void sources.refetch()} />}
      {sources.isSuccess && profiles.length === 0 && <EmptyState title="No profile yet."><p>Add a profile first, then the accounts that belong to it.</p></EmptyState>}
      {profiles.map((p) => (
        <section className="sec" key={p.id} aria-labelledby={`h-${p.id}`}>
          <h2 id={`h-${p.id}`}>{p.label}<span className="h-sub">{p.pan_masked ?? "no PAN given"}</span></h2>
          <div>
            {p.sources.length === 0 ? <p className="strip-note">No sources under this profile yet.</p> : (
              <table role="table">
                <caption>Sources under {p.label}</caption>
                <thead role="rowgroup"><tr role="row">
                  <th role="columnheader" scope="col">Source</th><th role="columnheader" scope="col">Kind</th><th role="columnheader" scope="col">Status</th>
                  <th role="columnheader" scope="col" className="n">Balance</th><th role="columnheader" scope="col">Basis</th><th role="columnheader" scope="col">Enter a balance</th>
                </tr></thead>
                <tbody role="rowgroup">{p.sources.map((s) => <SourceRow key={s.id} s={s} />)}</tbody>
              </table>
            )}
          </div>
        </section>
      ))}
      <BrokerPanel />
      <CasPanel />
      <section className="sec" aria-labelledby="h-add">
        <h2 id="h-add">Add</h2>
        <div><AddProfile />{profiles.length > 0 && <AddSource profiles={profiles} />}</div>
      </section>
    </>
  );
}
