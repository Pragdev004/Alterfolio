import { useState } from "react";

import { useClearSelection, useConsent, useForgetKey, useProviders, useSaveKey, useSelectModel } from "../../shared/api/queries";
import type { ProviderOut } from "../../shared/api/types";
import { ErrorState } from "../../shared/ui/States";

/** The model picker. A key is sent once and cleared from the field at once; the server keeps it in memory only. */
function Hosted({ p, selected }: { p: ProviderOut; selected: string | null }) {
  const [key, setKey] = useState("");
  const [model, setModel] = useState("");
  const save = useSaveKey();
  const forget = useForgetKey();
  const consent = useConsent();
  const select = useSelectModel();
  const error = save.error ?? forget.error ?? consent.error ?? select.error;
  return (
    <fieldset className="provider">
      <legend>{p.label}{selected === p.id ? " (in use)" : ""}</legend>
      <p><small>{p.note}</small></p>
      <p>
        <label htmlFor={`key-${p.id}`}><span className="k-label">API key</span></label>{" "}
        <input id={`key-${p.id}`} type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} placeholder={p.configured ? "A key is set" : "Paste your key"} />{" "}
        <button type="button" className="btn" disabled={!key || save.isPending} onClick={() => save.mutate({ provider: p.id, key }, { onSuccess: () => setKey("") })}>Save key</button>
        {p.key_source === "app" && <button type="button" className="btn-link" onClick={() => forget.mutate(p.id)}>Forget key</button>}
      </p>
      {p.key_source && <p><small>Key from {p.key_source === "app" ? "this session (memory only; gone on restart)" : "the environment"}.</small></p>}
      <p>
        <label><input type="checkbox" checked={p.consent} onChange={(e) => consent.mutate({ provider: p.id, agreed: e.target.checked })} />{" "}
          I agree that facts and passages from my analysis (never my PAN, accounts or trades) are sent to {p.label}.</label>
      </p>
      <p>
        <label htmlFor={`model-${p.id}`}><span className="k-label">Model id</span></label>{" "}
        <input id={`model-${p.id}`} value={model} onChange={(e) => setModel(e.target.value)} />{" "}
        <button type="button" className="btn" disabled={!model.trim() || select.isPending} onClick={() => select.mutate({ provider: p.id, model: model.trim() })}>Use this model</button>
      </p>
      {error && <ErrorState error={error} />}
    </fieldset>
  );
}

function Local({ p, selected }: { p: ProviderOut; selected: string | null }) {
  const select = useSelectModel();
  return (
    <fieldset className="provider">
      <legend>{p.label}{selected === p.id ? " (in use)" : ""}</legend>
      <p><small>{p.note}</small></p>
      {p.reachable === false && <p className="strip-note">No local server was found. Start Ollama and reopen this tab.</p>}
      {p.models.length > 0 && (
        <ul>{p.models.map((m) => <li key={m}><button type="button" className="btn" disabled={select.isPending} onClick={() => select.mutate({ provider: p.id, model: m })}>Use {m}</button></li>)}</ul>
      )}
      {select.isError && <ErrorState error={select.error} />}
    </fieldset>
  );
}

export function ModelTab() {
  const providers = useProviders();
  const clear = useClearSelection();
  const data = providers.data;
  return (
    <>
      <div className="title"><h1>Model</h1><span className="sub">Who writes the wording</span></div>
      {providers.isError && <ErrorState error={providers.error} onRetry={() => void providers.refetch()} />}
      {data && (
        <>
          <p className="lede" aria-label="Where data goes">{data.egress_text}</p>
          <p role="status">{data.selected ? `In use: ${data.selected.provider}, ${data.selected.model}.` : data.default_is_offline ? "In use: the offline template (no model)." : "In use: the model set in the environment."}</p>
          {data.selected && <p><button type="button" className="btn-link" onClick={() => clear.mutate()}>Go back to the default</button></p>}
          {data.providers.map((p) => p.local ? <Local key={p.id} p={p} selected={data.selected?.provider ?? null} /> : <Hosted key={p.id} p={p} selected={data.selected?.provider ?? null} />)}
        </>
      )}
    </>
  );
}
