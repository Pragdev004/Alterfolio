import { ArrowUp, ShieldCheck, Sparkle } from "@phosphor-icons/react";
import { useState } from "react";

import { useCopilot } from "../../app/copilotContext";
import { ApiError } from "../../shared/api/errors";
import { useCopilotAsk, useCopilotPreview, useFundamentalsAudit, useImportStatus, useMeta } from "../../shared/api/queries";
import type { CopilotTool } from "../../shared/api/types";
import { BentoCard, Pill, type Cols } from "../../shared/ui/bento";
import { StatusCode } from "../../shared/ui/StatusCode";
import { AnalystOffline, ErrorState } from "../../shared/ui/States";
import { MAX_QUESTION, useToolForm } from "../copilot/shared";

const STARTERS: { text: string; tool: CopilotTool }[] = [
  { text: "Explain my statutory charge drag", tool: "digital_auditor" },
  { text: "Which holdings fail Graham-Buffett checks?", tool: "fundamental_researcher" },
  { text: "Summarize my import coverage gaps", tool: "digital_auditor" },
];

type Mode = CopilotTool | "breakdown";

/** Ask about your own numbers. Nothing is sent until you press Ask; Preview shows exactly what a model would receive. */
export function CopilotCard({ cols = 4 }: { cols?: Cols }) {
  const meta = useMeta();
  const audit = useFundamentalsAudit();
  const status = useImportStatus();
  const drawer = useCopilot();
  const form = useToolForm(meta.data?.latest_sealed_as_of.iso ?? "");
  const ask = useCopilotAsk();
  const preview = useCopilotPreview();
  const [mode, setMode] = useState<Mode>("auto");
  const flagged = (audit.data?.holdings ?? []).reduce((n, h) => n + h.summary.flagged, 0);
  const hasHoldings = (audit.data?.holdings ?? []).length > 0;
  const reset = () => { ask.reset(); preview.reset(); };
  const run = (e: React.FormEvent) => { e.preventDefault(); const b = form.body(); if (b) { preview.reset(); ask.mutate(b); } };
  const pickMode = (m: Mode) => {
    setMode(m);
    if (m === "breakdown") { drawer.open({ question: "", tool: "auto", tab: "breakdown" }); return; }
    form.setTool(m);
    reset();
  };
  const consent = ask.error instanceof ApiError && ask.error.code === "consent_required";
  const offline = ask.error instanceof ApiError && (ask.error.kind !== "client" || ask.error.code === "ai_provider_not_configured");
  const a = ask.data;
  return (
    <BentoCard id="copilot-card" title="Ask about your numbers" icon={<Sparkle size={18} aria-hidden />} cols={cols}
      plain="Ask in plain words. Answers use only numbers this app has already computed, and never advice.">
      <div className="badges">
        <Pill tone="ok" icon={<ShieldCheck size={14} weight="fill" aria-hidden />}>Grounded in computed ledger only</Pill>
        <Pill tone="info">Zero advice</Pill>
      </div>
      <dl className="cp-tiles">
        <div className="cp-tile">
          <dt className="k-label">Audit flags</dt>
          <dd>{hasHoldings ? <span className="stat-fig">{flagged}</span> : <span className="na">Unavailable</span>}</dd>
        </div>
        <div className="cp-tile">
          <dt className="k-label">Import batches</dt>
          <dd>{status.data ? <span className="stat-fig">{status.data.batches.length}</span> : <span className="na">Unavailable</span>}</dd>
        </div>
      </dl>
      <div className="chips-row" role="group" aria-label="Starter questions">
        {STARTERS.map((s) => (
          <button key={s.text} type="button" className="chip-btn" onClick={() => { form.setQuestion(s.text); setMode(s.tool); form.setTool(s.tool); reset(); }}>{s.text}</button>
        ))}
      </div>
      <form className="cp-form" onSubmit={run} aria-label="Ask about your numbers">
        <div style={{ position: "relative" }}>
          <input className="cp-input" aria-label="Question about your verified numbers" placeholder="Ask anything about your verified numbers..." maxLength={MAX_QUESTION}
            value={form.question} disabled={ask.isPending} onChange={(e) => { form.setQuestion(e.target.value); reset(); }} />
        </div>
        <div className="cp-ctl">
          <label>As of
            <input type="date" aria-label="As of date" value={form.date} max={form.sealed || undefined} disabled={!form.sealed || ask.isPending} onChange={(e) => { form.setAsOf(e.target.value || null); reset(); }} />
          </label>
          <label>Tool
            <select aria-label="Tool" value={mode} onChange={(e) => pickMode(e.target.value as Mode)}>
              <option value="auto">Automatic</option>
              <option value="digital_auditor">Auditor</option>
              <option value="fundamental_researcher">Researcher</option>
              <option value="breakdown">Breakdown (opens panel)</option>
            </select>
          </label>
          <button type="button" className="btn-link" disabled={!form.ready || preview.isPending} onClick={() => { const b = form.body(); if (b) preview.mutate(b); }}>Preview payload</button>
          <button type="submit" className="btn" style={{ marginLeft: "auto", display: "inline-flex", alignItems: "center", gap: 6 }} disabled={!form.ready || ask.isPending}>
            <ArrowUp size={16} weight="bold" aria-hidden />{ask.isPending ? "Working" : "Ask"}
          </button>
        </div>
      </form>
      {preview.isError && <ErrorState error={preview.error} />}
      {preview.data && (
        <div>
          <p className="bento-note">{preview.data.leaves_this_computer ? "A real question sends these facts to the provider." : "Nothing leaves this computer for this provider."}</p>
          <ul className="chips" style={{ margin: "8px 0", padding: 0, listStyle: "none" }}>{preview.data.facts.map((f) => <li key={f.name} className="chip">{f.name}: {f.display}</li>)}</ul>
          <details className="accordion"><summary>Exact prompt</summary><pre className="prompt" aria-label="Exact prompt">{preview.data.prompt}</pre></details>
        </div>
      )}
      {consent && <p role="alert" className="bento-note">This provider needs your consent before anything is sent. Open the Copilot panel, Model tab, and agree there.</p>}
      {ask.isError && !consent && (offline ? <AnalystOffline /> : <ErrorState error={ask.error} />)}
      {a && (
        <div>
          <ul className="codes" aria-label="How this answer was made">
            {a.answer_source === "template" && <li><StatusCode>Template answer</StatusCode></li>}
            <li>{a.verified ? <StatusCode>Numbers checked</StatusCode> : <StatusCode hold>Unverified: showing the raw facts</StatusCode>}</li>
          </ul>
          <p className="cp-answer">{a.text}</p>
        </div>
      )}
    </BentoCard>
  );
}
