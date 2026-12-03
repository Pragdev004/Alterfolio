import { useState } from "react";

import type { CopilotAskIn, CopilotTool } from "../../shared/api/types";

export const MAX_QUESTION = 2000;
export const TOOLS: { id: CopilotTool; label: string }[] = [
  { id: "auto", label: "Automatic" },
  { id: "digital_auditor", label: "Digital auditor (ledger, costs, charges)" },
  { id: "fundamental_researcher", label: "Fundamental researcher (a holding and its documents)" },
];

/** Question, date and tool choice shared by Ask and Prompt pack. The date defaults to the server's latest sealed day. */
export function useToolForm(sealed: string, initial?: { question?: string; tool?: CopilotTool; isin?: string } | null) {
  const [question, setQuestion] = useState(initial?.question ?? "");
  const [asOf, setAsOf] = useState<string | null>(null);
  const [tool, setTool] = useState<CopilotTool>(initial?.tool ?? "auto");
  const [isin, setIsin] = useState(initial?.isin ?? "");
  const date = asOf ?? sealed;
  const ready = Boolean(question.trim() && date);
  const body = (): CopilotAskIn | null =>
    ready ? { question, as_of: date, tool, ...(tool === "fundamental_researcher" && isin ? { holding_isin: isin } : {}) } : null;
  return { question, setQuestion, date, setAsOf, tool, setTool, isin, setIsin, ready, body, sealed };
}

export function Question({ form, disabled, onChange }: { form: ReturnType<typeof useToolForm>; disabled: boolean; onChange: () => void }) {
  return (
    <>
      <p>
        <label htmlFor="question"><span className="k-label">Your question</span></label><br />
        <textarea id="question" rows={3} maxLength={MAX_QUESTION} value={form.question} disabled={disabled} className="ask-box"
          onChange={(e) => { form.setQuestion(e.target.value); onChange(); }} />
      </p>
      <p>
        <label htmlFor="ask-date"><span className="k-label">As of</span></label>{" "}
        <input id="ask-date" type="date" value={form.date} max={form.sealed || undefined} disabled={!form.sealed || disabled}
          onChange={(e) => { form.setAsOf(e.target.value || null); onChange(); }} />
      </p>
    </>
  );
}
