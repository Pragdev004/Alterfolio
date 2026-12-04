import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { GLOSSARY } from "../../shared/glossary";
import { Pill } from "../../shared/ui/bento";
import { TermHint } from "../../shared/ui/TermHint";
import { recordedCharges, recordedStatusGaps, scenarios } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const ADVICE = /\b(buy|sell|should|recommend)\b/i;

describe("term hints", () => {
  it("opens on click with a plain explanation, tied to the button, and closes with Escape", async () => {
    render(<p>Your <TermHint term="realized" /> so far</p>);
    const btn = screen.getByRole("button", { name: "Realized profit" });
    expect(btn).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("note")).toBeNull();
    await userEvent.click(btn);
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent(GLOSSARY.realized.text);
    expect(btn).toHaveAttribute("aria-expanded", "true");
    expect(btn).toHaveAttribute("aria-describedby", note.id);
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("note")).toBeNull();
    expect(btn).toHaveFocus();
  });

  it("opens from the keyboard and closes on a click elsewhere; custom words keep the explanation", async () => {
    render(<div><p>The <TermHint term="charges">fees and taxes</TermHint> add up.</p><button type="button">elsewhere</button></div>);
    screen.getByRole("button", { name: "fees and taxes" }).focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByRole("note")).toHaveTextContent("STT");
    await userEvent.click(screen.getByRole("button", { name: "elsewhere" }));
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("every explanation is short, plain, and free of advice wording", () => {
    for (const [key, e] of Object.entries(GLOSSARY)) {
      expect(`${e.label} ${e.text}`, key).not.toMatch(ADVICE);
      expect(e.text.split(/[.!?]\s/).length, `${key} is at most a few sentences`).toBeLessThanOrEqual(4);
      expect(e.text, key).not.toMatch(/[₹%]/); // a definition carries no amount or rate
    }
    expect(Object.keys(GLOSSARY)).toEqual(expect.arrayContaining(["realized", "unrealized", "charges", "corporate", "gsec", "grahamBuffett", "skillLuck", "bias", "cas"]));
  });

  it("the terms appear where a beginner meets them", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Portfolio value and performance" });
    for (const name of ["Realized, after charges", "Unrealized", "What are statutory charges?", "10Y G-Sec benchmark", "Corporate actions", "CAS reconciliation"]) {
      expect(await screen.findByRole("button", { name })).toBeInTheDocument();
    }
  });
});

describe("no advice wording in the guidance this layer adds", () => {
  // The existing Costs test covers that screen's own words; this covers what the guide layer writes on every screen.
  it.each(["/overview", "/holdings", "/trips", "/costs", "/sources", "/upload"])("%s", async (path) => {
    serve("full");
    renderApp(path);
    await screen.findByRole("heading", { level: 1 });
    await new Promise((r) => setTimeout(r, 300));
    const mine = [...document.querySelectorAll(".plain, .rail, .steps, .orient, .unavail-why, .tl-legend, .step-text, .term-btn")].map((e) => e.textContent).join(" ");
    expect(mine.length).toBeGreaterThan(50);
    expect(mine).not.toMatch(ADVICE);
  });
});

describe("portfolio checklist on Overview", () => {
  const card = async () => within((await screen.findByRole("heading", { name: "Your portfolio checklist" })).closest("section")!);

  it("with no trades the first step is to log one or upload a CSV", async () => {
    serve("empty");
    renderApp("/overview");
    const c = await card();
    expect(await c.findByText(/Start with one trade/)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Upload a Zerodha CSV" })).toHaveAttribute("href", "/upload");
    await userEvent.click(c.getByRole("button", { name: "Log your first trade" }));
    expect(await screen.findByRole("dialog", { name: "Log a trade" })).toBeInTheDocument();
  });

  it("missing date ranges get a calm prompt with a link to the upload page", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));
    renderApp("/overview");
    const c = await card();
    expect(await c.findByText(/Some date ranges are missing from your trade history/)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Upload missing CSVs" })).toHaveAttribute("href", "/upload");
  });

  it("rejected rows alone get their own prompt", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json({ ...recordedStatusGaps, gaps: [], gap_text: null })));
    renderApp("/overview");
    const c = await card();
    expect(await c.findByText(/rows in your uploads were rejected/)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Review the upload results" })).toHaveAttribute("href", "/upload#previous");
  });

  it("with no CAS statement it explains why one helps and that the password is never saved", async () => {
    serve("valued");
    renderApp("/overview");
    const c = await card();
    expect(await c.findByText(/mutual funds or shares outside this tradebook/)).toBeInTheDocument();
    expect(c.getByText(/never saved/)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Add a CAS statement" })).toHaveAttribute("href", "/sources");
  });

  it("process observations come from the API and link to the exact card", async () => {
    serve("valued");
    server.use(
      http.get("*/portfolio/charges", () => HttpResponse.json(recordedCharges.estimated)),
      http.get("*/api/fundamentals/audit", () => HttpResponse.json({
        as_of: "2026-11-30", as_of_display: "30 Nov 2026", disclaimer: "d", benchmark_text: "b", empty_text: "",
        holdings: [{ symbol: "T1", isin: "INE000T01010", name: "T1", has_statements: true, summary: { passed: 5, flagged: 2, unavailable: 1, text: "t" }, notes: [], citations: [], copilot_question: "q", groups: [] }],
      })),
    );
    renderApp("/overview");
    const c = await card();
    const total = recordedCharges.estimated.totals!.total_display;
    expect(await c.findByText(total)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "See where charges go" })).toHaveAttribute("href", "/overview#charges");
    expect(await c.findByText(/2 checklist items are flagged for a closer look/)).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Open the checklist" })).toHaveAttribute("href", "/holdings#h-checklist");
    expect(c.getByRole("link", { name: "Review your habits" })).toHaveAttribute("href", "/holdings#bias");
    expect(c).toBeTruthy();
    expect(card).toBeTruthy();
  });

  it("when everything is in place it says nothing needs attention", async () => {
    serve("valued");
    server.use(
      http.get("*/sources/cas", () => HttpResponse.json({ empty_text: "", snapshot: { id: "1", source_label: "CDSL", period_display: "p", pan_masked: "XXXXX1234E", freshness_text: "f", total_note: "t", warning_count: 0, overlap_count: 0, not_in_ledger_display: "₹0.00", not_in_ledger_value: "0", recorded_at: "2026-12-01T00:00:00Z", holdings: [] } })),
      http.get("*/api/analysis/biases", () => HttpResponse.json({ ...scenarios.valued.biases, biases: [] })),
    );
    renderApp("/overview");
    expect(await (await card()).findByText(/Nothing needs your attention right now/)).toBeInTheDocument();
  });
});

describe("friendly Unavailable and empty states", () => {
  it("skill versus luck with too few round trips says what it needs, in plain words, and what to do", async () => {
    serve("few");
    renderApp("/holdings");
    const c = (await screen.findByRole("heading", { name: "Skill versus luck" })).closest("section")!;
    expect(await within(c).findByText(/Needs at least 10 completed round trips \(a position fully exited\)/)).toBeInTheDocument();
    expect(within(c).getByText("Unavailable")).toBeInTheDocument();
    expect(within(c).getByRole("link", { name: "Upload older tradebooks" })).toHaveAttribute("href", "/upload");
  });

  it("net worth that cannot be worked out points to where balances are entered", async () => {
    serve("valued");
    renderApp("/overview");
    const hero = (await screen.findByRole("heading", { name: "Portfolio value and performance" })).closest("section")!;
    expect(await within(hero).findByRole("link", { name: "Add balances" })).toHaveAttribute("href", "/sources");
  });

  it("a bank's cash-flow checks are Unavailable with a 'normal for banks' badge", async () => {
    const check = (id: string, status: string, reason: string) => ({ id, label: id, status, reason, metrics: [], evidence: [] });
    serve("valued");
    server.use(http.get("*/api/fundamentals/audit", () => HttpResponse.json({
      as_of: "2026-11-30", as_of_display: "30 Nov 2026", disclaimer: "d", benchmark_text: "b", empty_text: "",
      holdings: [{ symbol: "BANKX", isin: "INE000B01010", name: "Bank X", has_statements: true, summary: { passed: 3, flagged: 0, unavailable: 2, text: "3 passed, 0 flagged, 2 unavailable" }, notes: [], citations: [], copilot_question: "q",
        groups: [{ id: "BUFFETT", label: "Cash and capital quality", checks: [check("cash_conversion", "UNAVAILABLE", "cash-flow checks are not applied to banks"), check("promoter_pledge", "UNAVAILABLE", "promoter pledge is not ingested")] }] }],
    })));
    renderApp("/holdings");
    const summary = await screen.findByText("3 passed, 0 flagged, 2 unavailable");
    await userEvent.click(summary.closest("summary")!);
    const badges = screen.getAllByText("Normal for banks and NBFCs");
    expect(badges).toHaveLength(1); // only the bank-sector reason gets it
  });
});

describe("meaning never rests on colour alone", () => {
  it.each(["ok", "flag", "info", "muted"] as const)("a %s pill carries an icon and words", (tone) => {
    const { container } = render(<Pill tone={tone}>Some words</Pill>);
    expect(container.querySelector("svg")).not.toBeNull();
    expect(screen.getByText("Some words")).toBeInTheDocument();
  });
});

describe("sidebar", () => {
  it("shows labels and hints, collapses to icons, and remembers it", async () => {
    serve("full");
    renderApp("/overview");
    const nav = screen.getByRole("navigation", { name: "Screens" });
    expect(within(nav).getByText("Your money snapshot")).toBeInTheDocument();
    expect(within(nav).getByText("What you own and how you trade")).toBeInTheDocument();
    expect(within(nav).getByRole("button", { name: "Ask About Your Numbers" })).toBeInTheDocument();
    await userEvent.click(within(nav).getByRole("button", { name: "Collapse sidebar" }));
    expect(document.querySelector(".app")).toHaveClass("rail-collapsed");
    expect(window.localStorage.getItem("alterfolio.sidebar")).toBe("collapsed");
    expect(within(nav).getByRole("link", { name: "Overview" })).toHaveAttribute("data-tip", "Overview"); // the tooltip names it when labels are hidden
    await userEvent.click(within(nav).getByRole("button", { name: "Expand sidebar" }));
    expect(document.querySelector(".app")).not.toHaveClass("rail-collapsed");
  });

  it("links with a #hash scroll to the card they name", async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    serve("valued");
    renderApp("/holdings#bias");
    await screen.findByRole("heading", { name: "Behavioural bias cost" });
    await vi.waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect((scrolled.mock.contexts[0] as HTMLElement).id).toBe("bias");
  });
});
