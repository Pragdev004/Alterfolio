import { CheckCircle, Plus, X } from "@phosphor-icons/react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { useLogTradeDialog } from "../../app/logTradeContext";
import { useLogTrade } from "../../shared/api/queries";
import type { TradeInBody, TradeOut } from "../../shared/api/types";
import { Pill } from "../../shared/ui/bento";
import { ErrorState } from "../../shared/ui/States";
import { fadeOut, popOut, useExit, type Leave } from "../../shared/ui/exitMotion";
import { useDialog } from "../../shared/ui/useDialog";

/** The header and page-level button that opens the dialog. */
export function LogTradeButton({ compact = false, cta = false }: { compact?: boolean; cta?: boolean }) {
  const dialog = useLogTradeDialog();
  return (
    <button type="button" className={cta ? "cta" : compact ? "btn btn-compact" : "btn"} onClick={dialog.open} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
      <Plus size={16} weight="bold" aria-hidden />Log trade
    </button>
  );
}

const DECIMAL = /^\d+(\.\d+)?$/;
const POSITIVE = (v: string) => DECIMAL.test(v) && /[1-9]/.test(v);

interface Form {
  symbol: string; isin: string; name: string; side: "BUY" | "SELL"; exchange: "NSE" | "BSE"; assetType: "STOCK" | "ETF";
  quantity: string; price: string; date: string; fee: string; taxes: string;
}
const EMPTY: Form = { symbol: "", isin: "", name: "", side: "BUY", exchange: "NSE", assetType: "STOCK", quantity: "", price: "", date: "", fee: "", taxes: "" };

/** What is wrong with the form, in plain words. The server still validates everything again: limits, oversell, ISIN format. */
function problems(f: Form): Record<string, string> {
  const out: Record<string, string> = {};
  if (!f.symbol.trim()) out.symbol = "Enter the symbol.";
  if (f.isin.trim().length !== 12) out.isin = "An ISIN has 12 characters, like INE002A01018.";
  if (!POSITIVE(f.quantity.trim())) out.quantity = "Enter a quantity above zero, digits and a dot only.";
  if (!POSITIVE(f.price.trim())) out.price = "Enter a price above zero, digits and a dot only.";
  if (!f.date) out.date = "Pick the trade date.";
  for (const [key, v] of [["fee", f.fee], ["taxes", f.taxes]] as const) if (v.trim() && !DECIMAL.test(v.trim())) out[key] = "Digits and a dot only, or leave it empty.";
  return out;
}

const toBody = (f: Form): TradeInBody => ({
  symbol: f.symbol.trim().toUpperCase(), isin: f.isin.trim().toUpperCase(), name: f.name.trim() || f.symbol.trim().toUpperCase(),
  asset_type: f.assetType, exchange: f.exchange, side: f.side, quantity: f.quantity.trim(), price_per_unit: f.price.trim(),
  trade_timestamp: `${f.date}T04:00:00Z`, // 09:30 in India: the trade date is what matters here
  market_session: "REGULAR", currency: "INR", status: "EXECUTED", brokerage_fee: f.fee.trim() || "0", taxes: f.taxes.trim() || "0",
});

function Field({ id, label, error, hint, children }: { id: string; label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && !error && <small className="hint">{hint}</small>}
      {error && <small className="field-error" role="alert">{error}</small>}
    </div>
  );
}

/** The panel pops out as it popped in, and the dimmed backdrop fades with it. */
const leave = (el: HTMLElement): Leave[] => [[el, popOut], [el.parentElement, fadeOut]];

/** Enter one trade. It goes through `POST /trades`, the same ledger path and validation as any manual trade, then every screen refetches. */
export function LogTradeDialog({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const close = useExit(ref, onClose, leave);
  useDialog(ref, close);
  const log = useLogTrade();
  const [f, setF] = useState<Form>(EMPTY);
  const [shown, setShown] = useState(false);
  const [done, setDone] = useState<TradeOut | null>(null);
  // The panel that had focus is replaced when a trade is recorded (and again on "Log another"), so focus moves to the new panel's first control.
  useEffect(() => { ref.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus(); }, [done]);
  const bad = problems(f);
  const set = <K extends keyof Form>(k: K, v: Form[K]) => { setF((cur) => ({ ...cur, [k]: v })); if (log.isError) log.reset(); };
  const err = (k: string) => (shown ? bad[k] : undefined);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setShown(true);
    if (Object.keys(bad).length > 0) return;
    log.mutate(toBody(f), { onSuccess: (trade) => setDone(trade) });
  };
  const again = () => { setF({ ...EMPTY, exchange: f.exchange }); setShown(false); setDone(null); log.reset(); };
  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div ref={ref} className="modal" role="dialog" aria-modal="true" aria-labelledby="log-trade-h">
        <header className="modal-head">
          <h2 id="log-trade-h">Log a trade</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={close}><X size={18} aria-hidden /></button>
        </header>
        {done ? (
          <div className="modal-body" role="status">
            <p className="done"><CheckCircle size={22} weight="fill" aria-hidden /> Trade recorded</p>
            <p className="bento-note">{done.side} {done.quantity_display} {done.symbol} at {done.price_per_unit_display}. Holdings, profit and loss, charges and trips are refreshing.</p>
            <div className="modal-actions">
              <button type="button" className="btn" data-autofocus onClick={again}>Log another</button>
              <button type="button" className="btn-link" onClick={close}>Done</button>
            </div>
          </div>
        ) : (
          <form className="modal-body" onSubmit={submit} noValidate aria-label="Log a trade">
            <p className="bento-note">One trade at a time. A CSV or CAS upload stays available for bulk history. Sells above what you held on that date are refused, as with any typed trade.</p>
            <div className="seg-row" role="radiogroup" aria-label="Side">
              {(["BUY", "SELL"] as const).map((s) => (
                <label key={s} className={f.side === s ? "seg on" : "seg"}><input type="radio" name="side" value={s} checked={f.side === s} onChange={() => set("side", s)} />{s === "BUY" ? "Bought" : "Sold"}</label>
              ))}
              <span className="seg-gap" />
              {(["NSE", "BSE"] as const).map((x) => (
                <label key={x} className={f.exchange === x ? "seg on" : "seg"}><input type="radio" name="exchange" value={x} checked={f.exchange === x} onChange={() => set("exchange", x)} />{x}</label>
              ))}
            </div>
            <div className="grid-2">
              <Field id="lt-symbol" label="Symbol" error={err("symbol")}><input id="lt-symbol" data-autofocus value={f.symbol} maxLength={20} autoComplete="off" onChange={(e) => set("symbol", e.target.value)} /></Field>
              <Field id="lt-isin" label="ISIN" error={err("isin")}><input id="lt-isin" value={f.isin} maxLength={12} autoComplete="off" spellCheck={false} onChange={(e) => set("isin", e.target.value.toUpperCase())} /></Field>
            </div>
            <div className="grid-2">
              <Field id="lt-name" label="Company name (optional)" hint="Defaults to the symbol."><input id="lt-name" value={f.name} maxLength={80} onChange={(e) => set("name", e.target.value)} /></Field>
              <Field id="lt-type" label="Type"><select id="lt-type" value={f.assetType} onChange={(e) => set("assetType", e.target.value as Form["assetType"])}><option value="STOCK">Stock</option><option value="ETF">ETF</option></select></Field>
            </div>
            <div className="grid-3">
              <Field id="lt-qty" label="Quantity" error={err("quantity")}><input id="lt-qty" inputMode="decimal" value={f.quantity} onChange={(e) => set("quantity", e.target.value)} /></Field>
              <Field id="lt-price" label="Price per unit (₹)" error={err("price")}><input id="lt-price" inputMode="decimal" value={f.price} onChange={(e) => set("price", e.target.value)} /></Field>
              <Field id="lt-date" label="Trade date" error={err("date")}><input id="lt-date" type="date" value={f.date} onChange={(e) => set("date", e.target.value)} /></Field>
            </div>
            <div className="grid-2">
              <Field id="lt-fee" label="Brokerage (₹, optional)" error={err("fee")}><input id="lt-fee" inputMode="decimal" value={f.fee} onChange={(e) => set("fee", e.target.value)} /></Field>
              <Field id="lt-tax" label="Taxes and levies (₹, optional)" error={err("taxes")}><input id="lt-tax" inputMode="decimal" value={f.taxes} onChange={(e) => set("taxes", e.target.value)} /></Field>
            </div>
            <p className="bento-note"><Pill tone="info">Typed fees are used as entered</Pill> Leave them empty and ₹0 is recorded. Statutory charges are estimated only for imported tradebooks that carried no fees.</p>
            {log.isError && <ErrorState error={log.error} />}
            <div className="modal-actions">
              <button type="submit" className="btn" disabled={log.isPending}>{log.isPending ? "Recording" : "Record trade"}</button>
              <button type="button" className="btn-link" onClick={close}>Cancel</button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
