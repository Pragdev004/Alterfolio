import { useState } from "react";

import { SAMPLE_CAPTION, SAMPLE_HABITS, SAMPLE_LUCK, SAMPLE_NET } from "./sampleData";

type View = "net" | "habits" | "luck";
const VIEWS: [View, string][] = [["net", "Net result"], ["habits", "Habits"], ["luck", "Skill or luck"]];

/** A small, honest tour of the three main answers, using made-up data that sits in sampleData.ts. It makes no request and shows no
 * date, so nothing on it can read as live. */
export function SamplePreview() {
  const [view, setView] = useState<View>("net");
  const [afterCharges, setAfterCharges] = useState(false);
  return (
    <div className="land-preview" role="region" aria-label="Sample data preview">
      <div className="land-preview-top">
        <div className="seg-row" role="radiogroup" aria-label="Sample view">
          {VIEWS.map(([v, label]) => (
            <label key={v} className={view === v ? "seg on" : "seg"}>
              <input type="radio" name="sample-view" value={v} checked={view === v} onChange={() => setView(v)} />
              {label}
            </label>
          ))}
        </div>
        <span className="pill pill-flag">Sample data</span>
      </div>

      <div className="land-preview-body" aria-live="polite">
        {view === "net" && (
          <>
            <p className="bento-note">{SAMPLE_NET.trades}</p>
            <label className="check land-switch">
              <input type="checkbox" checked={afterCharges} onChange={(e) => setAfterCharges(e.target.checked)} />
              <span>Take off charges</span>
            </label>
            {afterCharges ? (
              <dl className="rows-dl land-rows">
                <div><dt>Before charges</dt><dd>{SAMPLE_NET.before}</dd></div>
                {SAMPLE_NET.charges.map((c) => <div key={c.label}><dt>{c.label}</dt><dd>{c.value}</dd></div>)}
                <div><dt>Total charges</dt><dd>{SAMPLE_NET.totalCharges}</dd></div>
                <div className="land-total"><dt>Profit after charges</dt><dd>{SAMPLE_NET.after}</dd></div>
              </dl>
            ) : (
              <dl className="rows-dl land-rows">
                <div className="land-total"><dt>Profit before charges</dt><dd>{SAMPLE_NET.before}</dd></div>
              </dl>
            )}
          </>
        )}
        {view === "habits" && (
          <ul className="land-findings">
            {SAMPLE_HABITS.map((h) => <li key={h.title}><strong>{h.title}</strong><span>{h.text}</span></li>)}
            <li className="bento-note">In the app, each finding lists the trades behind it.</li>
          </ul>
        )}
        {view === "luck" && <p className="land-reading">{SAMPLE_LUCK}</p>}
      </div>
      <p className="bento-note land-caption">{SAMPLE_CAPTION}</p>
    </div>
  );
}
