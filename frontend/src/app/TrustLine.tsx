import { ShieldCheck } from "@phosphor-icons/react";

/** The promise in one line, with the method behind it one click away. Every statement here is a rule the code enforces. */
export function TrustLine() {
  return (
    <div className="trust-block">
      <p className="trust-line"><ShieldCheck size={14} weight="fill" aria-hidden />Educational, not advice. Numbers come only from your ledger.</p>
      <details className="trust-notes">
        <summary>How numbers are made</summary>
        <ul>
          <li>Every figure is worked out by plain, tested code from the trades you entered or uploaded.</li>
          <li>The Copilot only explains numbers the app already computed. It never produces one.</li>
          <li>A missing price or value says Unavailable. It is never estimated, and rates not yet verified say so on the page.</li>
          <li>Your PAN is kept masked only. Look for dotted-underline words: each opens a plain-English definition.</li>
        </ul>
      </details>
    </div>
  );
}
