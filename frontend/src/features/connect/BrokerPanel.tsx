import { PlugsConnected } from "@phosphor-icons/react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { useBrokers, useDisconnectBroker } from "../../shared/api/queries";
import { Pill } from "../../shared/ui/bento";
import { ConnectBrokerDialog } from "./ConnectBrokerDialog";
import { HistoryStep } from "./HistoryStep";
import { SyncNow } from "./SyncNow";

/** What the page says when the broker's login sends the browser back with a stable result code (never a token or a server message). */
const RETURNED: Record<string, string> = {
  connected: "Authorised. You can sync now.",
  state_mismatch: "That login did not start from this app, so nothing was connected. Start again.",
  not_started: "Start from step 2: enter your details, then authorise.",
  bad_credentials: "The broker did not accept the login. Check the key, the secret and the redirect address, then try again.",
  token_expired: "The login expired. Authorise again.",
  unavailable: "The broker did not answer. Try again shortly.",
};

/** The button that opens the three-step dialog, for screens that only need the entry point (Upload). */
export function ConnectBrokerButton({ children = "Connect a broker instead" }: { children?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="btn" onClick={() => setOpen(true)}><PlugsConnected size={16} aria-hidden /> {children}</button>
      {open && <ConnectBrokerDialog onClose={() => setOpen(false)} />}
    </>
  );
}

/** Brokers you can connect instead of uploading a file: each with what it can fetch, whether it is authorised, and one action per state. */
export function BrokerPanel() {
  const brokers = useBrokers();
  const disconnect = useDisconnectBroker();
  const [params] = useSearchParams();
  const [dialog, setDialog] = useState<{ code: string } | null>(null);
  const list = brokers.data ?? [];
  const returned = params.get("result");
  if (brokers.isPending || (brokers.isSuccess && list.length === 0)) return null; // nothing to show until the server has said which brokers it offers
  return (
    <section className="sec" aria-labelledby="h-brokers">
      <h2 id="h-brokers">Connect a broker<span className="h-sub">Instead of uploading a file</span></h2>
      <div>
        {returned && <p role="status" className="strip-note">{RETURNED[returned] ?? "The login did not finish. Start again."}</p>}
        <p className="strip-note">Alterfolio can only read your trades from a broker, never place an order. Each broker's limit is shown so you know what it can fetch.</p>
        {brokers.isError && <p role="alert" className="reason">The list of brokers could not be loaded.</p>}
        <ul className="broker-list">
          {list.map((b) => (
            <li key={b.code} className="broker-row">
              <div>
                <strong>{b.name}</strong> {b.connected ? <Pill tone="ok">Authorised</Pill> : <Pill tone="muted">Not connected</Pill>}
                <p className="strip-note">{b.limit_text}</p>
                {b.connected_text && <p className="strip-note">{b.connected_text}</p>}
                {b.last_sync_text && <p className="strip-note">{b.last_sync_text}</p>}
                {b.connected && <HistoryStep broker={b} />}
              </div>
              <div className="broker-actions">
                {b.connected && <SyncNow code={b.code} name={b.name} />}
                <button type="button" className="btn-link" onClick={() => setDialog({ code: b.code })}>{b.connected ? "Authorise again" : "Connect"}</button>
                {b.connected && <button type="button" className="btn-link" onClick={() => disconnect.mutate(b.code)} disabled={disconnect.isPending}>Disconnect</button>}
              </div>
            </li>
          ))}
        </ul>
        <p><button type="button" className="btn" onClick={() => setDialog({ code: "" })}><PlugsConnected size={16} aria-hidden /> Connect a broker</button></p>
      </div>
      {dialog && <ConnectBrokerDialog key={dialog.code} initialCode={dialog.code} onClose={() => setDialog(null)} />}
    </section>
  );
}
