import { useEffect, useState } from "react";

import { useMakePack, useMeta, useVerifyPack } from "../../shared/api/queries";
import { ErrorState } from "../../shared/ui/States";
import { StatusCode } from "../../shared/ui/StatusCode";
import { Question, TOOLS, useToolForm } from "./shared";

/** Use a chat you already pay for: copy a number-locked prompt out, paste the reply back, and only a checked reply is shown. */
export function PackTab() {
  const meta = useMeta();
  const make = useMakePack();
  const verify = useVerifyPack();
  const form = useToolForm(meta.data?.latest_sealed_as_of.iso ?? "");
  const [reply, setReply] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => { document.title = "Prompt pack · Alterfolio"; }, []);
  const pack = make.data;
  const build = (e: React.FormEvent) => { e.preventDefault(); const b = form.body(); if (b) { verify.reset(); setReply(""); make.mutate(b); } };
  const copy = async () => { if (pack) { await navigator.clipboard.writeText(pack.prompt); setCopied(true); } };
  return (
    <>
      <div className="title"><h1>Prompt pack</h1><span className="sub">Use your own subscription</span></div>
      <p className="lede">Nothing is sent from here. You copy the prompt yourself. It holds only your question and the computed facts for the chosen tool.</p>
      <form onSubmit={build} aria-label="Build a prompt pack">
        <Question form={form} disabled={make.isPending} onChange={() => { make.reset(); setCopied(false); }} />
        <p>
          <label htmlFor="pack-tool"><span className="k-label">Tool</span></label>{" "}
          <select id="pack-tool" value={form.tool} onChange={(e) => form.setTool(e.target.value as typeof form.tool)}>
            {TOOLS.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </p>
        <p><button type="submit" className="btn" disabled={!form.ready || make.isPending}>Build prompt</button></p>
      </form>
      {make.isError && <ErrorState error={make.error} />}
      {pack && (
        <section className="sec" aria-label="Your prompt">
          <ol>{pack.instructions.map((i) => <li key={i}>{i}</li>)}</ol>
          <pre className="prompt" aria-label="Prompt to copy">{pack.prompt}</pre>
          <p><button type="button" className="btn" onClick={() => void copy()}>{copied ? "Copied" : "Copy prompt"}</button> <small>Valid for {pack.expires_in_minutes} minutes.</small></p>
          <p>
            <label htmlFor="pack-reply"><span className="k-label">Paste the reply</span></label><br />
            <textarea id="pack-reply" rows={5} maxLength={4000} className="ask-box" value={reply} onChange={(e) => { setReply(e.target.value); verify.reset(); }} />
          </p>
          <p><button type="button" className="btn" disabled={!reply.trim() || verify.isPending} onClick={() => verify.mutate({ pack_id: pack.pack_id, answer_text: reply })}>Verify</button></p>
        </section>
      )}
      {verify.isError && <ErrorState error={verify.error} />}
      {verify.data && (
        <section className="sec" aria-label="Verification result">
          <p>{verify.data.verified ? <StatusCode>Numbers checked</StatusCode> : <StatusCode hold>Not accepted: showing the raw facts</StatusCode>}</p>
          {verify.data.problems.length > 0 && <ul aria-label="Problems">{verify.data.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
          <p style={{ whiteSpace: "pre-line", maxWidth: "70ch" }}>{verify.data.text}</p>
        </section>
      )}
    </>
  );
}
