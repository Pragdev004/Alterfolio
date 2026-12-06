import { Check, Copy } from "@phosphor-icons/react";
import { useState } from "react";

import type { BrokerOut } from "../../shared/api/types";

const MIN = 8; // the server checks the real rule; this only stops an empty submit

function CopyRow({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(value); setCopied(true); } catch { setCopied(false); }
  };
  return (
    <p>
      <span className="k-label">{label}</span>
      <span className="copy-row">
        <input readOnly aria-label={label} value={value} onFocus={(e) => e.currentTarget.select()} />
        <button type="button" className="btn-link" onClick={() => void copy()}><Copy size={16} aria-hidden /> {copied ? "Copied" : "Copy"}</button>
      </span>
    </p>
  );
}

/** A live, step-by-step guide to making your own app at the broker. The words and the values to copy are the server's. Steps tick as you go: the first
 * two when you say you did them, the key step when both fields are filled. The secret is sent once, cleared here at once, and held only in server memory. */
export function OwnAppGuide({ broker, pending, error, onSubmit }: {
  broker: BrokerOut; pending: boolean; error: string | null; onSubmit: (key: string, secret: string) => void;
}) {
  const steps = broker.own_app_guide;
  const last = steps.length - 1;
  const keyStep = Math.max(0, last - 1);
  const [done, setDone] = useState<boolean[]>(() => steps.map(() => false));
  const [pick, setPick] = useState<number | null>(null);
  const [key, setKey] = useState("");
  const [secret, setSecret] = useState("");
  const filled = key.trim().length >= MIN && secret.trim().length >= MIN;
  const finished = (i: number) => (i === keyStep ? filled : i === last ? false : done[i] === true);
  const current = steps.findIndex((_, i) => !finished(i));
  const shown = pick ?? (current === -1 ? last : current);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const k = key.trim();
    const s = secret.trim();
    setSecret("");
    onSubmit(k, s);
  };
  const mark = (i: number) => { setDone((d) => d.map((v, j) => (j === i ? true : v))); setPick(null); };

  return (
    <form onSubmit={submit} aria-label={`Set up your own ${broker.name} app`}>
      <p className="strip-note">A free app of your own at {broker.name.split(" ")[0]} lets your account log in. About two minutes, once. Alterfolio can only read your trades.</p>
      <ol className="guide">
        {steps.map((s, i) => {
          const state = finished(i) ? "done" : i === current ? "current" : "todo";
          return (
            <li key={s.title} className={`guide-step ${state}`} data-state={state}>
              <button type="button" className="guide-head" aria-expanded={shown === i} onClick={() => setPick(shown === i ? -1 : i)}>
                <span className="node">{state === "done" ? <Check size={14} weight="bold" aria-hidden /> : i + 1}</span>
                <span>{s.title}</span>
                <span className="sr-only">{state === "done" ? " (done)" : state === "current" ? " (now)" : ""}</span>
              </button>
              {shown === i && (
                <div className="guide-body">
                  <p>{s.body}</p>
                  {s.url && <p><a className="btn-link" href={s.url} target="_blank" rel="noopener noreferrer">Open this page</a></p>}
                  {s.copies.map((c) => <CopyRow key={c.label} label={c.label} value={c.value} />)}
                  {i === keyStep && (
                    <>
                      <p><label htmlFor="own-key"><span className="k-label">API key</span></label><br />
                        <input id="own-key" autoComplete="off" spellCheck={false} maxLength={64} value={key} onFocus={() => setPick(keyStep)} onChange={(e) => setKey(e.target.value)} /></p>
                      <p><label htmlFor="own-secret"><span className="k-label">API secret</span></label><br />
                        <input id="own-secret" type="password" autoComplete="off" spellCheck={false} maxLength={128} value={secret} onFocus={() => setPick(keyStep)} onChange={(e) => setSecret(e.target.value)} /></p>
                    </>
                  )}
                  {i === keyStep && filled && <p><button type="button" className="btn-link" onClick={() => setPick(last)}>Next</button></p>}
                  {i < keyStep && !finished(i) && <p><button type="button" className="btn-link" onClick={() => mark(i)}>I have done this</button></p>}
                  {i === last && (
                    <p>
                      <button type="submit" className="btn" disabled={pending || !filled}>{pending ? "Starting…" : `Authorise on ${broker.name.split(" ")[0]}`}</button>
                      {!filled && <span className="strip-note"> Paste your key and secret first (step {keyStep + 1}).</span>}
                    </p>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ol>
      {error && <p role="alert" className="reason">{error}</p>}
    </form>
  );
}
