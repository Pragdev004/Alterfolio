# Alterview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline) with superpowers:test-driven-development. Steps use `- [ ]`.
> **No commits or pushes** (owner instruction): every "Checkpoint" step runs checks only.

**Goal:** One calm front door, Alterview (views Portfolio and Assets), plus a separate Habits destination; plain headlines, jargon behind
hints, list-first Assets, and Unavailable states that offer one next step.

**Architecture:** Frontend only. Regroup `DESTINATIONS` in `AppShell.tsx` (routes unchanged), change static copy, add glossary entries,
add one small `NextStep` component. No backend, schema, `schema.d.ts` or `holdout.jsonl` change; no number is formatted or invented.

**Tech Stack:** React 18, TypeScript, React Router 6, Vitest + Testing Library + MSW, existing `TermHint` and `.more` patterns.

Run everything from `frontend/`. Fast loop: `npm test -- --run --maxWorkers=4 <path>`. Spec: `docs/superpowers/specs/2026-12-04-alterview-design.md`
(amended: `/audit` stays with Alterview because it renders the Assets screen).

## File map
- Modify `src/app/AppShell.tsx` (destinations), `src/app/profile.ts` (landing labels), `src/app/Placeholders.tsx` (404 link text)
- Modify `src/features/overview/OverviewScreen.tsx` (h1, purpose, headlines, labels, retry), `src/features/holdings/HoldingsScreen.tsx` (order, hints, retry)
- Modify `src/shared/glossary.ts` (new terms); Create `src/shared/ui/NextStep.tsx` (+ test)
- Tests changed on purpose: `AppShell.test.tsx`, `NoticeBar.test.tsx`, `Preferences.test.tsx`, `OverviewScreen.test.tsx`, `Guide.test.tsx`, `Chapters.test.tsx`,
  `Hardening.test.tsx`, `LogTrade.test.tsx`, `TripCharts.test.tsx` (title only), `e2e/live.spec.ts` (edited, not run)

### Task 1: Alterview and Habits destinations

**Files:** Modify `src/app/AppShell.tsx:22-27`; Test `src/app/AppShell.test.tsx:14-43`, `NoticeBar.test.tsx:37`, `Guide.test.tsx:191,197`.

- [ ] **Step 1: Rewrite the navigation tests (they fail first).** Replace the first four `it` blocks of `AppShell.test.tsx` with:

```tsx
  it("has four destinations in the rail, plus the brand link", () => {
    serve("full");
    renderApp("/overview");
    const rail = screen.getByRole("navigation", { name: "Screens" });
    expect(["Alterview", "Habits", "Statements & Privacy", "Add Trades"].map((n) => within(rail).getByRole("link", { name: n }))).toHaveLength(4);
    expect(within(rail).getAllByRole("link")).toHaveLength(5); // the four destinations and the Alterfolio home mark
    expect(within(rail).getByRole("link", { name: "Alterview" })).toHaveAttribute("aria-current", "page");
  });

  it("Alterview holds the Portfolio and Assets views and keeps their old URLs", () => {
    serve("full");
    renderApp("/holdings");
    const rail = screen.getByRole("navigation", { name: "Screens" });
    expect(within(rail).getByRole("link", { name: "Alterview" })).toHaveAttribute("aria-current", "page");
    const sub = screen.getByRole("navigation", { name: "Alterview sections" });
    expect(["Portfolio", "Assets"].map((n) => within(sub).getByRole("link", { name: n }))).toHaveLength(2);
  });

  it("Habits holds Trips and Costs", () => {
    serve("full");
    renderApp("/trips");
    const rail = screen.getByRole("navigation", { name: "Screens" });
    expect(within(rail).getByRole("link", { name: "Habits" })).toHaveAttribute("aria-current", "page");
    const sub = screen.getByRole("navigation", { name: "Habits sections" });
    expect(["Trips", "Costs"].map((n) => within(sub).getByRole("link", { name: n }))).toHaveLength(2);
  });

  it("Upload is its own destination, Add Trades", () => {
    serve("full");
    renderApp("/upload");
    expect(within(screen.getByRole("navigation", { name: "Screens" })).getByRole("link", { name: "Add Trades" })).toHaveAttribute("aria-current", "page");
  });

  it("/audit shows the Alterview screen", () => {
    serve("full");
    renderApp("/audit");
    expect(within(screen.getByRole("navigation", { name: "Screens" })).getByRole("link", { name: "Alterview" })).toHaveAttribute("aria-current", "page");
  });
```

In `NoticeBar.test.tsx:37-38` change the link to `"Habits"` and the heading to `{ level: 1, name: "Trips" }`.
In `Guide.test.tsx:191-192` use `"Your portfolio and what you own"` and `"How you trade and what it costs"`; at `:197` use `name: "Alterview"` and `"data-tip", "Alterview"`.

- [ ] **Step 2: Run, expect FAIL.** `npm test -- --run src/app/AppShell.test.tsx src/app/NoticeBar.test.tsx src/features/overview/Guide.test.tsx`
  Expected: failures naming the missing "Alterview"/"Habits" links.

- [ ] **Step 3: Implement.** In `AppShell.tsx` replace the first two entries of `DESTINATIONS`:

```tsx
  { label: "Alterview", hint: "Your portfolio and what you own", to: "/overview", paths: ["/overview", "/holdings", "/audit"], icon: SquaresFour,
    tabs: [["/overview", "Portfolio"], ["/holdings", "Assets"]] },
  { label: "Habits", hint: "How you trade and what it costs", to: "/trips", paths: ["/trips", "/costs"], icon: ShieldCheck,
    tabs: [["/trips", "Trips"], ["/costs", "Costs"]] },
```

- [ ] **Step 4: Run, expect PASS** (same command). Other navigation consumers (`Glance.tsx` and `TripCharts.tsx` comments) change wording only.

- [ ] **Step 5: Checkpoint.** `npx tsc --noEmit && npx eslint src`. No commit.

### Task 2: Portfolio says what it is, in plain headlines

**Files:** Modify `OverviewScreen.tsx:62-84,147,152`; Test `OverviewScreen.test.tsx:25`, `Preferences.test.tsx:48`, `Chapters.test.tsx:59,68-71`, `Hardening.test.tsx` (the "Where it went" heading).

- [ ] **Step 1: Failing tests.** In `Chapters.test.tsx` replace the old headline strings with the new ones (below), and add to `describe("page chapters")`:

```tsx
  it("the page says what Alterview is, in one plain sentence", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Alterview" });
    expect(screen.getByText(/what you own and what it has cost you, worked out from your own trades/)).toBeInTheDocument();
    expect(document.title).toBe("Portfolio · Alterview");
  });
```
New headlines: `"Your next steps"`, `"Is your history complete?"`, `"Ask about any number"`, `"Where your money went, and what it cost"`,
`"Every figure, if you want the detail"` (keep `"A few things you might ask."`). Update the `h1` name `"Overview"` to `"Alterview"` in
`OverviewScreen.test.tsx:25` and `Preferences.test.tsx:48`; replace the old "Where it went" heading in `Hardening.test.tsx`.

- [ ] **Step 2: Run, expect FAIL.** `npm test -- --run src/features/overview/Chapters.test.tsx src/features/overview/OverviewScreen.test.tsx src/app/Preferences.test.tsx src/features/overview/Hardening.test.tsx`

- [ ] **Step 3: Implement** in `OverviewScreen.tsx`: the five `Band title=` values as above; `document.title = "Portfolio · Alterview"`; and in the hero:

```tsx
          <h1 className="eyebrow">Alterview</h1>
          <p className="greeting-h">Welcome back, {displayName(profile)}</p>
          <p className="sub">Alterview shows what you own and what it has cost you, worked out from your own trades. Educational, not advice.</p>
```
Landing labels in `app/profile.ts`: `"/overview"` → `"Alterview: Portfolio"`, and the `"/holdings"` entry (if present) → `"Alterview: Assets"`; `Placeholders.tsx` link text → `Go to Alterview`.

- [ ] **Step 4: Run, expect PASS.** Also `e2e/live.spec.ts:8` regex `/Overview/` → `/Alterview/` (edited, not run).
- [ ] **Step 5: Checkpoint.** `npx tsc --noEmit && npx eslint src`.

### Task 3: Assets, list first, hints on the columns

**Files:** Modify `shared/glossary.ts`, `HoldingsScreen.tsx`; Test `HoldingsScreen.test.tsx`, `LogTrade.test.tsx:29-33`, `NoticeBar.test.tsx`, `TripCharts.test.tsx:38`.

- [ ] **Step 1: Failing tests.** Add to `HoldingsScreen.test.tsx` inside `describe("Holdings")`:

```tsx
  it("the list comes first and the checks wait one click below it", async () => {
    serve("valued");
    renderApp("/holdings");
    const table = await screen.findByRole("table");
    const checks = screen.getByText("Checks on what you hold and where trades went wrong").closest("details")!;
    expect(table.compareDocumentPosition(checks) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(checks).not.toHaveAttribute("open");
  });

  it("each hard column says what it means in plain words", async () => {
    serve("valued");
    renderApp("/holdings");
    const table = await screen.findByRole("table");
    await userEvent.click(within(table).getByRole("button", { name: "Avg price" }));
    expect(screen.getByRole("note")).toHaveTextContent(GLOSSARY.avgPrice.text);
  });
```
(add `import userEvent from "@testing-library/user-event";` and `import { GLOSSARY } from "../../shared/glossary";`). The Assets heading is now `"Assets"`:
in `LogTrade.test.tsx` and `NoticeBar.test.tsx` any `{ level: 1, name: "Holdings" }` becomes `"Assets"`; rename the test titles that say "Holdings & Habits"; `TripCharts.test.tsx:38` describe title → `"Where trades went wrong (Assets)"`.

- [ ] **Step 2: Run, expect FAIL.** `npm test -- --run src/features/holdings`
- [ ] **Step 3: Implement.** Add to `GLOSSARY` (plain, no figures or advice):

```ts
  avgPrice: { label: "Average price", text: "What you paid per share on average across your buys, before charges." },
  invested: { label: "Invested", text: "The total you paid for the shares you still hold." },
  marketValue: { label: "Market value", text: "What those shares are worth at the latest price the source returned. A missing price is never estimated." },
  cashflow: { label: "Trading cashflow", text: "Money that moved because of your trades: sales bring money in and buys send it out. It ignores what your shares are worth now." },
```
In `HoldingsScreen.tsx` use hints in `HEAD` (`<TermHint term="avgPrice">Avg price</TermHint>`, `invested` → "Invested", `marketValue` → "Market value",
`<TermHint term="unrealized">P&amp;L</TermHint>`), change the `h1` to `Assets` and the title to `"Assets · Alterview"`, and move `<AuditSummary />` and
`<TroubleCard />` out of the top and into, after the table block:

```tsx
      {s && s.holdings_count > 0 && (
        <details className="more">
          <summary>Checks on what you hold and where trades went wrong<CaretDown className="ins-caret" size={16} aria-hidden /></summary>
          <AuditSummary />
          <TroubleCard />
        </details>
      )}
```
(import `CaretDown` and `TermHint`). `RejectedRowsWarning` stays at the top: it affects every figure. `ChecklistSection` stays after the checks.

- [ ] **Step 4: Run, expect PASS.** Run `npm test -- --run src/features/holdings src/features/trips src/features/trade src/app`.
- [ ] **Step 5: Checkpoint.** `npx tsc --noEmit && npx eslint src`.

### Task 4: Plain labels behind hints in "Show every figure"

**Files:** Modify `OverviewScreen.tsx` (`Row`, the three sections); Test `OverviewScreen.test.tsx`.

- [ ] **Step 1: Failing test.** Add to `describe("Overview")`:

```tsx
  it("the detail rows use plain labels, and the hard ones open a definition", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: /Trading cashflow/ });
    for (const label of ["Money in from sales", "Money out for purchases", "Net money in or out", "Profit you locked in, before charges", "Profit you locked in, after estimated charges", "Profit on paper"]) {
      expect(screen.getAllByText(label).length, label).toBeGreaterThan(0);
    }
    expect(screen.queryByText("Credits (sells)")).toBeNull();
  });
```
- [ ] **Step 2: Run, expect FAIL.** `npm test -- --run src/features/overview/OverviewScreen.test.tsx`
- [ ] **Step 3: Implement.** In `Row` change `label: string` to `label: ReactNode` (import `ReactNode`, `TermHint`). Labels:
`<><TermHint term="realized">Profit you locked in</TermHint>, before charges</>`, the same with `, after estimated charges`,
`<TermHint term="unrealized">Profit on paper</TermHint>`, `"Money in from sales"`, `"Money out for purchases"`, and
`<TermHint term="cashflow">Net money in or out</TermHint>`. The `h2 "Trading cashflow"` stays (an existing test finds it).
`getAllByText` is used because a `TermHint` wraps its label in a span; if a row's text splits across nodes use `getAllByText((_, el) => el?.textContent === label)`.
- [ ] **Step 4: Run, expect PASS.** Run the whole `src/features/overview` folder; the glossary test in `Guide.test.tsx` also checks the new entries for advice wording.
- [ ] **Step 5: Checkpoint.** `npx tsc --noEmit && npx eslint src`.

### Task 5: One next step beside an Unavailable state

**Files:** Create `shared/ui/NextStep.tsx`, `shared/ui/NextStep.test.tsx`; Modify `OverviewScreen.tsx` (`Body`), `HoldingsScreen.tsx`.

- [ ] **Step 1: Failing tests.** Create `NextStep.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { NextStep } from "./NextStep";

describe("NextStep", () => {
  it("a retry is a button that runs the retry", async () => {
    const retry = vi.fn();
    render(<NextStep retry={retry}>Refresh prices</NextStep>);
    await userEvent.click(screen.getByRole("button", { name: "Refresh prices" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("a link goes to the screen that fixes it", () => {
    render(<MemoryRouter><NextStep to="/sources">Review sources</NextStep></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Review sources" })).toHaveAttribute("href", "/sources");
  });
});
```
and in `OverviewScreen.test.tsx` a case: a non-COMPLETE overview (`{ ...recordedOverview.valued, status: "PARTIAL" }`, served with `useOverview`) shows a button
`Refresh prices` that refetches. In `HoldingsScreen.test.tsx`: the `serve("holdings")` PARTIAL scenario shows `Refresh prices` beside the status line.
- [ ] **Step 2: Run, expect FAIL** (module not found).
- [ ] **Step 3: Implement** `NextStep.tsx`:

```tsx
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** The one thing to do about a gap, next to the server's own reason. The reason is never rewritten; this only adds the action. */
export function NextStep({ retry, to, children }: { retry?: () => void; to?: string; children: ReactNode }) {
  if (retry) return <button type="button" className="btn-link" onClick={retry}>{children}</button>;
  return <Link className="btn-link" to={to ?? "/overview"}>{children}</Link>;
}
```
Use it: `Body` takes `onRetry`; after the freshness note when `o.status !== "COMPLETE"` render `<NextStep retry={onRetry}>Refresh prices</NextStep>`; replace the
stale-sources `Link` with `<NextStep to="/sources">Review sources</NextStep>`; in `HoldingsScreen` render `<NextStep retry={() => void summary.refetch()}>Refresh prices</NextStep>`
after the status text when `s.status_label !== "COMPLETE"`.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Checkpoint.** `npx tsc --noEmit && npx eslint src`.

### Task 6: Verify before declaring done

- [ ] `npx tsc --noEmit`, `npx eslint src`, `npm test -- --run --maxWorkers=4`, `npm run build`, `~/.claude/skills/impeccable/scripts/impeccable.cmd detect --json src`.
- [ ] Report exact counts. Known pre-existing: one unhandled MSW error from `UploadScreen.test.tsx`. Not verifiable here: Playwright specs, the real ledger, motion feel, popovers inside the
  table wrapper (check `.term-pop` is not clipped by `.tbl-wrap` in a browser).
- [ ] Update `docs/plans`? No new plan file: this plan is the record. Do not commit; do not touch `schema.d.ts` or `holdout.jsonl`.

## Self-review
Spec coverage: navigation (T1), headlines and purpose (T2), list first and hints (T3), plain labels behind details (T4), next steps (T5), verification (T6). Names used
consistently: `NextStep` props `retry`, `to`; glossary keys `avgPrice`, `invested`, `marketValue`, `cashflow`; check heading text identical in T3 test and implementation.
