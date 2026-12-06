import { ArrowsClockwise } from "@phosphor-icons/react";
import { useLayoutEffect, useRef, useState } from "react";

import { ApiError } from "../../shared/api/errors";
import { useBrokers, useConnectBroker } from "../../shared/api/queries";
import { ConnectBrokerDialog } from "./ConnectBrokerDialog";

const reason = (e: unknown) => (e instanceof ApiError ? e.message || "That was not accepted." : "Something went wrong. Nothing was saved.");

/** One strip per broker whose login has ended (or, for a daily-login broker, probably has). The sentence is the server's. One click asks the
 * server to start the broker's own login and sends the browser there; a broker that needs a pasted token opens the dialog instead. */
export function ReconnectBanner() {
  const brokers = useBrokers();
  const connect = useConnectBroker();
  const [later, setLater] = useState<string[]>([]);
  const [dialog, setDialog] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const stack = useRef<HTMLDivElement>(null);
  const due = (brokers.data ?? []).filter((b) => b.needs_reconnect && !later.includes(b.code));
  const showing = due.length > 0;

  // The floating notice sits at the top of the page; it reads --reconnect-h so it starts below this strip instead of covering it.
  useLayoutEffect(() => {
    const root = document.documentElement;
    const el = stack.current;
    if (!showing || !el) { root.style.removeProperty("--reconnect-h"); return; }
    const set = () => root.style.setProperty("--reconnect-h", `${el.offsetHeight}px`);
    set();
    if (typeof ResizeObserver === "undefined") return () => root.style.removeProperty("--reconnect-h");
    const watch = new ResizeObserver(set);
    watch.observe(el);
    return () => { watch.disconnect(); root.style.removeProperty("--reconnect-h"); };
  }, [showing]);

  if (!showing && !dialog) return null;

  const go = (code: string, auth: "redirect" | "paste") => {
    if (auth === "paste") { setDialog(code); return; }
    setBusy(code);
    connect.mutate(code, {
      onSuccess: (step) => { if (step.kind === "redirect" && step.url) window.location.assign(step.url); else setDialog(code); },
      onSettled: () => setBusy(null),
    });
  };

  return (
    <>
      <div ref={stack} className="reconnect-stack">
      {due.map((b) => (
        <section key={b.code} className="reconnect-bar" role="region" aria-label={`Reconnect ${b.name}`}>
          <ArrowsClockwise className="notice-ico" size={20} weight="fill" aria-hidden />
          <p className="brief">{b.reconnect_text}</p>
          <button type="button" className="btn" onClick={() => go(b.code, b.auth)} disabled={busy === b.code}>
            {busy === b.code ? "Opening…" : "Reconnect"}
          </button>
          <button type="button" className="btn-link" onClick={() => setLater((l) => [...l, b.code])}>Later</button>
          {connect.isError && busy === null && connect.variables === b.code && <p role="alert" className="reason">{reason(connect.error)}</p>}
        </section>
      ))}
      </div>
      {dialog && <ConnectBrokerDialog key={dialog} initialCode={dialog} onClose={() => setDialog(null)} />}
    </>
  );
}
