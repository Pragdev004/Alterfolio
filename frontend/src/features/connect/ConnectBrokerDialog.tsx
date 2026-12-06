import { Check, Copy, X } from "@phosphor-icons/react";
import { useRef, useState } from "react";
import { createPortal } from "react-dom";

import { ApiError } from "../../shared/api/errors";
import { useBrokers, useConnectBroker, usePasteBrokerToken } from "../../shared/api/queries";
import type { BrokerOut } from "../../shared/api/types";
import { fadeOut, popOut, useExit, type Leave } from "../../shared/ui/exitMotion";
import { useDialog } from "../../shared/ui/useDialog";
import { HistoryStep } from "./HistoryStep";
import { OwnAppGuide } from "./OwnAppGuide";
import { SyncNow } from "./SyncNow";

const LABELS = ["Choose", "Connect", "Authorise"] as const;
const reason = (e: unknown) => (e instanceof ApiError ? e.message || "That was not accepted." : "Something went wrong. Nothing was saved.");
const leave = (el: HTMLElement): Leave[] => [[el, popOut], [el.parentElement, fadeOut]];

/** Connect a broker in three steps: choose it, connect (one click; the server uses Alterfolio's own registered app, so nobody types a key),
 * authorise on the broker's own page. A pasted token (Groww) is sent once, cleared at once, and held only in the server's memory. */
export function ConnectBrokerDialog({ onClose, initialCode = "" }: { onClose: () => void; initialCode?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const close = useExit(ref, onClose, leave);
  useDialog(ref, close);
  const brokers = useBrokers();
  const [code, setCode] = useState(initialCode);
  const [step, setStep] = useState<1 | 2 | 3>(initialCode ? 2 : 1);
  const [token, setToken] = useState("");
  const [copied, setCopied] = useState(false);
  const connect = useConnectBroker();
  const paste = usePasteBrokerToken();
  const list = brokers.data ?? [];
  const broker: BrokerOut | undefined = list.find((b) => b.code === code);
  const live = broker?.connected === true;
  const [own, setOwn] = useState(false);
  const guided = (broker?.own_app_guide.length ?? 0) > 0;
  const showGuide = broker?.auth === "redirect" && guided && (!broker.configured || own); // no server app, or the user's account is not the server app's owner

  const submitConnect = (e: React.FormEvent) => {
    e.preventDefault();
    if (broker?.configured) connect.mutate(broker.code, { onSuccess: () => setStep(3) });
  };
  const submitOwn = (api_key: string, api_secret: string) => {
    if (broker) connect.mutate({ code: broker.code, api_key, api_secret }, { onSuccess: () => setStep(3) });
  };
  const submitToken = (e: React.FormEvent) => {
    e.preventDefault();
    if (!broker) return;
    const t = token.trim();
    setToken("");
    paste.mutate({ code: broker.code, access_token: t });
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(broker?.redirect_uri ?? ""); setCopied(true); } catch { setCopied(false); }
  };

  return createPortal( // at the top of the document: inside the page's animated container a fixed dialog is placed against the tall page, not the window
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div ref={ref} className="modal" role="dialog" aria-modal="true" aria-labelledby="connect-h">
        <header className="modal-head">
          <h2 id="connect-h">Connect a broker</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={close}><X size={18} aria-hidden /></button>
        </header>
        <ol className="stepper" aria-label={`Step ${step} of 3`}>
          {LABELS.map((label, i) => (
            <li key={label} className={step > i + 1 || (step === 3 && live) ? "done" : "todo"} aria-current={step === i + 1 ? "step" : undefined}>
              <span className="node">{step > i + 1 || (i === 2 && live) ? <Check size={16} weight="bold" aria-hidden /> : i + 1}</span>
              <span>{label}</span>
            </li>
          ))}
        </ol>
        <div className="modal-body">
          {brokers.isError && <p role="alert" className="reason">The list of brokers could not be loaded. Close this and try again.</p>}

          {step === 1 && (
            <>
              <p><label htmlFor="broker-pick"><span className="k-label">Broker</span></label><br />
                <select id="broker-pick" value={code} onChange={(e) => setCode(e.target.value)}>
                  <option value="">Choose a broker</option>
                  {list.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
                </select></p>
              {broker && <p className="strip-note">{broker.limit_text}</p>}
              <div className="modal-actions">
                <button type="button" className="btn" disabled={!broker} onClick={() => setStep(2)}>Continue</button>
                <button type="button" className="btn-link" onClick={close}>Cancel</button>
              </div>
            </>
          )}

          {step === 2 && broker && showGuide && (
            <>
              <OwnAppGuide broker={broker} pending={connect.isPending} error={connect.isError ? reason(connect.error) : null} onSubmit={submitOwn} />
              <div className="modal-actions">
                {broker.configured && <button type="button" className="btn-link" onClick={() => setOwn(false)}>Use the one-click login instead</button>}
                <button type="button" className="btn-link" onClick={() => setStep(1)}>Back</button>
              </div>
            </>
          )}

          {step === 2 && broker && !showGuide && (
            <form onSubmit={broker.auth === "redirect" ? submitConnect : (e) => { e.preventDefault(); setStep(3); }} aria-label={`Connect ${broker.name}`}>
              {broker.auth === "redirect" && broker.configured && (
                <>
                  <p>Alterfolio will open {broker.name}'s own login page. You type no key and no secret, and Alterfolio never sees your password.</p>
                  <p className="strip-note">It can read your trades only: it has no way to place an order. {broker.limit_text}</p>
                  {guided && <p><button type="button" className="btn-link" onClick={() => setOwn(true)}>Logging in with a different {broker.name.split(" ")[0]} account? Use your own app</button></p>}
                </>
              )}
              {broker.auth === "redirect" && !broker.configured && (
                <div role="note">
                  <p><strong>One-time setup is still to do on this server.</strong> Alterfolio needs to be registered as an app with {broker.name} once. {broker.setup_text}
                    {broker.setup_url && <> <a href={broker.setup_url} target="_blank" rel="noopener noreferrer">Open the broker page</a></>}</p>
                  <p><label htmlFor="redirect-uri"><span className="k-label">Redirect address to register</span></label>
                    <span className="copy-row">
                      <input id="redirect-uri" readOnly value={broker.redirect_uri} onFocus={(e) => e.currentTarget.select()} />
                      <button type="button" className="btn-link" onClick={() => void copy()}><Copy size={16} aria-hidden /> {copied ? "Copied" : "Copy"}</button>
                    </span></p>
                  <p className="strip-note">Then add the app's key and secret to <code>backend/.env</code> (see docs/broker-app-registration.md) and restart the server. This is done once, by whoever runs the server; users never see it.</p>
                </div>
              )}
              {broker.auth === "paste" && (
                <>
                  <p>{broker.setup_text}{broker.setup_url && <> <a href={broker.setup_url} target="_blank" rel="noopener noreferrer">Open the broker page</a></>}</p>
                  <p className="strip-note">{broker.limit_text}</p>
                </>
              )}
              {connect.isError && <p role="alert" className="reason">{reason(connect.error)}</p>}
              <div className="modal-actions">
                <button type="submit" className="btn" disabled={connect.isPending || (broker.auth === "redirect" && !broker.configured)}>
                  {connect.isPending ? "Connecting…" : broker.auth === "redirect" ? "Connect" : "Continue"}
                </button>
                <button type="button" className="btn-link" onClick={() => setStep(1)}>Back</button>
              </div>
            </form>
          )}

          {step === 3 && broker && (
            live ? (
              <div role="status">
                <p><strong>{broker.name} is authorised.</strong> {broker.connected_text}</p>
                <SyncNow code={broker.code} name={broker.name} />
                <HistoryStep broker={broker} />
                <div className="modal-actions"><button type="button" className="btn-link" onClick={close}>Done</button></div>
              </div>
            ) : broker.auth === "redirect" ? (
              <div>
                <p>You will go to {broker.name}'s own login page. Alterfolio never sees your password, and it can read your trades only: it has no way to place an order.</p>
                <p className="strip-note">After you log in, {broker.name} sends you back here to sync.</p>
                {guided && <p className="strip-note">{broker.own_app_guide[broker.own_app_guide.length - 1]!.body}</p>}
                <ConnectedLink broker={broker} url={connect.data?.url ?? null} />
                <div className="modal-actions"><button type="button" className="btn-link" onClick={() => setStep(2)}>Back</button></div>
              </div>
            ) : (
              <form onSubmit={submitToken} aria-label={`Authorise ${broker.name}`}>
                <p>Make an access token in {broker.name}'s settings and paste it here. {broker.limit_text}</p>
                <p><label htmlFor="broker-token"><span className="k-label">Access token</span></label><br />
                  <input id="broker-token" type="password" autoComplete="off" spellCheck={false} value={token} maxLength={4096} onChange={(e) => setToken(e.target.value)} required /></p>
                {paste.isError && <p role="alert" className="reason">{reason(paste.error)}</p>}
                <div className="modal-actions">
                  <button type="submit" className="btn" disabled={paste.isPending || !token.trim()}>{paste.isPending ? "Checking…" : "Authorise"}</button>
                  <button type="button" className="btn-link" onClick={() => setStep(2)}>Back</button>
                </div>
              </form>
            )
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}

function ConnectedLink({ broker, url }: { broker: BrokerOut; url: string | null }) {
  if (!url) return <p role="alert" className="reason">The login address is missing. Go back and continue again.</p>;
  return <p><a className="btn" href={url}>Authorise on {broker.name}</a></p>;
}
