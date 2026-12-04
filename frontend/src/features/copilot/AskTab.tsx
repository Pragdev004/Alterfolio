import { X } from "@phosphor-icons/react";
import { useEffect, useState } from "react";

import type { CopilotPreset } from "../../app/copilotContext";
import { ApiError } from "../../shared/api/errors";
import { useCopilotAsk, useCopilotPreview, useMeta } from "../../shared/api/queries";
import type { CopilotAskIn, CopilotTool } from "../../shared/api/types";
import { StatusCode } from "../../shared/ui/StatusCode";
import { AnalystOffline, ErrorState } from "../../shared/ui/States";
import { Question, TOOLS, useToolForm } from "./shared";

/** Ask with a chosen tool. "Preview" shows exactly what a model would be given; nothing is sent by previewing. */
export function AskTab({ preset = null }: { preset?: CopilotPreset | null }) {
  const meta = useMeta();
  const preview = useCopilotPreview();
  const ask = useCopilotAsk();
  const form = useToolForm(meta.data?.latest_sealed_as_of.iso ?? "", preset);
  const [pinned, setPinned] = useState(preset?.pin ?? null);
  useEffect(() => { document.title = "Ask · Alterfolio"; }, []);
  const body = (): CopilotAskIn | null => form.body();
  const run = (e: React.FormEvent) => { e.preventDefault(); const b = body(); if (b) { preview.reset(); ask.mutate(b); } };
  const consent = ask.error instanceof ApiError && ask.error.code === "consent_required";
  const offline = ask.error instanceof ApiError && (ask.error.kind !== "client" || ask.error.code === "ai_provider_not_configured");
  const a = ask.data;
  return (
    <>
      <div className="title"><h1>Ask</h1><span className="sub">Questions about your own numbers</span></div>
      <p className="lede">The Copilot only explains numbers the app has already computed. It never produces a number of its own, and it does not give advice.</p>
      {meta.isError && <ErrorState error={meta.error} onRetry={() => void meta.refetch()} />}
      {pinned && (
        <div className="pin" role="group" aria-label="Pinned context">
          <span className="pin-chip">About: {pinned}
            <button type="button" aria-label={`Remove pinned context: ${pinned}`} onClick={() => setPinned(null)}><X size={12} aria-hidden /></button>
          </span>
          <span className="pin-starters">
            {(preset?.questions ?? []).map((q) => <button key={q} type="button" className="chip-btn" onClick={() => { form.setQuestion(q); ask.reset(); preview.reset(); }}>{q}</button>)}
          </span>
        </div>
      )}
      <form onSubmit={run} aria-label="Ask the Copilot">
        <Question form={form} disabled={ask.isPending} onChange={() => { ask.reset(); preview.reset(); }} />
        <p>
          <label htmlFor="tool"><span className="k-label">Tool</span></label>{" "}
          <select id="tool" value={form.tool} onChange={(e) => form.setTool(e.target.value as CopilotTool)}>
            {TOOLS.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </p>
        {form.tool === "fundamental_researcher" && (
          <p>
            <label htmlFor="isin"><span className="k-label">Holding ISIN</span></label>{" "}
            <input id="isin" value={form.isin} maxLength={12} onChange={(e) => form.setIsin(e.target.value.toUpperCase())} />
            <small> Optional. Without it, the holding is picked by the symbols named in your question.</small>
          </p>
        )}
        <p>
          <button type="submit" className="btn" disabled={!form.ready || ask.isPending}>{ask.isPending ? "Working…" : "Ask"}</button>{" "}
          <button type="button" className="btn-link" disabled={!form.ready || preview.isPending} onClick={() => { const b = body(); if (b) preview.mutate(b); }}>Preview what would be sent</button>
        </p>
      </form>

      {preview.isError && <ErrorState error={preview.error} />}
      {preview.data && (
        <section className="sec" aria-label="Preview of what would be sent">
          <h2>Preview</h2>
          <p>{preview.data.provider.label}{preview.data.provider.model ? ` (${preview.data.provider.model})` : ""}. {preview.data.leaves_this_computer ? "A real question sends this to the provider." : "Nothing leaves this computer."}</p>
          {preview.data.consent_needed && <p className="strip-note">This provider needs your one-time consent first (Model tab).</p>}
          <ul className="chips">{preview.data.facts.map((f) => <li key={f.name} className="chip">{f.name}: {f.display}</li>)}</ul>
          <pre className="prompt" aria-label="Exact prompt">{preview.data.prompt}</pre>
          {preview.data.notes.map((n) => <p key={n}><small>{n}</small></p>)}
        </section>
      )}

      {consent && <p role="alert" className="strip-note">This provider needs your consent before anything is sent. Open the Model tab and agree there.</p>}
      {ask.isError && !consent && (offline ? <AnalystOffline /> : <ErrorState error={ask.error} />)}
      {a && (
        <section className="sec" aria-labelledby="h-answer">
          <h2 id="h-answer">Answer<span className="h-sub">As of {a.as_of}</span></h2>
          <ul className="codes" aria-label="How this answer was made">
            {a.answer_source === "template" && <li><StatusCode>Template answer</StatusCode></li>}
            <li>{a.verified ? <StatusCode>Numbers checked</StatusCode> : <StatusCode hold>Unverified: showing the raw facts</StatusCode>}</li>
          </ul>
          <p style={{ whiteSpace: "pre-line", maxWidth: "70ch" }}>{a.text}</p>
          <p className="strip-note" aria-label="What was sent">{a.egress.text}</p>
          {a.sources.length > 0 && (
            <aside aria-label="Sources"><h3>Sources</h3>
              <ul>{a.sources.map((s) => <li key={s.chunk_id}>{s.source_type} · {s.filing_date_display} · {s.doc_id} · {s.chunk_id}</li>)}</ul>
            </aside>
          )}
        </section>
      )}
    </>
  );
}
