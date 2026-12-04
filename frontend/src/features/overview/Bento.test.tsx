import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedCharges, recordedOverview, recordedOverviewRich, recordedStatusGaps } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";
import { shares, signedFractions, timeline } from "../../shared/ui/geometry";

const rich = () => {
  serve("valued");
  server.use(
    http.get("*/overview", () => HttpResponse.json(recordedOverviewRich)),
    http.get("*/portfolio/charges", () => HttpResponse.json(recordedCharges.estimated)),
    http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)),
  );
};

describe("chart geometry reads values only to place marks", () => {
  it("signed fractions are relative to the largest magnitude, and null stays null", () => {
    expect(signedFractions(["50", "-100", null, "0"])).toEqual([0.5, -1, null, 0]);
    expect(signedFractions(["0", "0"])).toEqual([0, 0]);
  });

  it("shares sum to one, ignore negatives, and are all zero for a zero total", () => {
    expect(shares(["1", "1", "2"])).toEqual([0.25, 0.25, 0.5]);
    expect(shares(["-5", "5"])).toEqual([0, 1]);
    expect(shares(["0", "0"])).toEqual([0, 0]);
  });

  it("a timeline places ranges by date and never draws a zero-width mark", () => {
    const spans = timeline([{ from: "2026-01-01", to: "2026-01-11" }, { from: "2026-01-21", to: "2026-01-21" }]);
    expect(spans[0]!.left).toBe(0);
    expect(spans[1]!.left).toBeCloseTo(100 - spans[1]!.width, 5);
    expect(spans[1]!.width).toBeGreaterThan(0);
  });
});

describe("Overview bento", () => {
  it("shows the five cards, each figure as the server's display string", async () => {
    rich();
    renderApp("/overview");
    const hero = (await screen.findByRole("heading", { name: "Portfolio value and performance" })).closest("section")!;
    expect(within(hero).getByText(recordedOverviewRich.holdings_value_display)).toBeInTheDocument();
    expect(within(hero).getAllByText(recordedOverviewRich.realized_net_display).length).toBeGreaterThan(0);
    for (const name of ["Tradebook coverage", "Ask about your numbers", "Where charges go", "Audit readiness"]) {
      expect(await screen.findByRole("heading", { name })).toBeInTheDocument();
    }
  });

  it("period pills other than ALL are disabled with the reason, never faked", async () => {
    rich();
    renderApp("/overview");
    const hero = (await screen.findByRole("heading", { name: "Portfolio value and performance" })).closest("section")!;
    const periods = within(hero).getByRole("group", { name: "Period" });
    expect(within(periods).getByRole("button", { name: "ALL" })).toHaveAttribute("aria-pressed", "true");
    for (const p of ["1M", "6M", "1Y"]) {
      const b = within(periods).getByRole("button", { name: p });
      expect(b).toBeDisabled();
      expect(b).toHaveAttribute("title", expect.stringContaining("not available from the API"));
    }
  });

  it("an unavailable part is a disabled bar and the word with the server's reason, never zero", async () => {
    rich();
    renderApp("/overview");
    const hero = (await screen.findByRole("heading", { name: "Portfolio value and performance" })).closest("section")!;
    expect(within(hero).getByRole("button", { name: "Unrealized: Unavailable" })).toBeDisabled();
    expect(within(hero).getAllByText("Unavailable").length).toBeGreaterThan(0);
    expect(within(hero).getByText(recordedOverviewRich.unrealized_unavailable_reason!)).toBeInTheDocument();
  });

  it("an empty ledger shows Unavailable with a reason, not placeholder numbers", async () => {
    serve("empty");
    server.use(http.get("*/overview", () => HttpResponse.json({ ...recordedOverview.empty, holdings_value: null, holdings_value_unavailable_reason: "No holdings are priced yet." })));
    renderApp("/overview");
    const hero = (await screen.findByRole("heading", { name: "Portfolio value and performance" })).closest("section")!;
    expect(within(hero).getByText("No holdings are priced yet.")).toBeInTheDocument();
  });

  it("coverage draws the covered ranges and the gap, with the server's sentence and an upload link", async () => {
    rich();
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Tradebook coverage" })).closest("section")!;
    expect(await within(card).findByRole("group", { name: /Covered and missing date ranges from 5 Jan 2026 to 9 Sep 2026/ })).toBeInTheDocument();
    expect(within(card).getByText(recordedStatusGaps.gaps[0]!.text!)).toBeInTheDocument();
    expect(within(card).getByRole("link", { name: "Upload missing CSV" })).toHaveAttribute("href", "/upload");
    expect(within(card).getByText("1 rejected row")).toBeInTheDocument();
  });

  it("with no upload the card says so and offers the first upload", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json({ batches: [], rejected_rows_total: 0, warning: null, coverage: [], gaps: [], gap_text: null })));
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Tradebook coverage" })).closest("section")!;
    expect(await within(card).findByRole("link", { name: "Upload tradebook" })).toHaveAttribute("href", "/upload");
  });

  it("the donut centre and legend are the server's charge strings, under a verified rates label", async () => {
    rich();
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Where charges go" })).closest("section")!;
    const totals = recordedCharges.estimated.totals!;
    expect(await within(card).findByRole("img", { name: `Charges by part, total ${totals.total_display}` })).toBeInTheDocument();
    const legend = within(card).getByRole("list", { name: "Charge parts" });
    expect(within(legend).getByText(totals.stt_display)).toBeInTheDocument();
    expect(within(legend).getByText(totals.dp_display)).toBeInTheDocument();
    expect(within(card).getByText(/Verified rates · 3 Dec 2026/)).toBeInTheDocument();
  });

  it("when charges are not needed the card says why instead of drawing a ring", async () => {
    serve("valued");
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Where charges go" })).closest("section")!;
    expect(await within(card).findByText(recordedCharges.notNeeded.status_text)).toBeInTheDocument();
    expect(within(card).queryByRole("list", { name: "Charge parts" })).toBeNull();
  });

  it("audit readiness lists corporate actions as Unavailable because the API does not expose them", async () => {
    rich();
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Audit readiness" })).closest("section")!;
    const row = (await within(card).findByText("Corporate actions")).closest("li")!;
    expect(row).toHaveTextContent("Unavailable");
    expect(row).toHaveTextContent("The API does not list applied splits or bonuses.");
    expect(within(card).getByText("Verified 3 Dec 2026")).toBeInTheDocument();
  });

  it("starter questions fill the box but send nothing until Ask is pressed", async () => {
    rich();
    let asked = 0;
    server.use(http.post("*/api/copilot/ask", () => { asked += 1; return HttpResponse.json({}); }));
    renderApp("/overview");
    const card = (await screen.findByRole("heading", { name: "Ask about your numbers" })).closest("section")!;
    await userEvent.click(within(card).getByRole("button", { name: "Explain my statutory charge drag" }));
    expect(within(card).getByLabelText("Question about your verified numbers")).toHaveValue("Explain my statutory charge drag");
    expect(within(card).getByLabelText("Tool")).toHaveValue("digital_auditor");
    expect(asked).toBe(0);
    expect(within(card).getByText("Grounded in computed ledger only")).toBeInTheDocument();
    expect(within(card).getByText("Zero advice")).toBeInTheDocument();
  });
});

describe("header search and the audit page", () => {
  it("searching goes to Holdings with the filter, and a filter with no match says so", async () => {
    serve("valued");
    const { router } = renderApp("/overview");
    await userEvent.type(await screen.findByRole("searchbox", { name: /Search ISIN, symbol, or audit check/ }), "zzznomatch{enter}");
    expect(router.state.location.pathname).toBe("/holdings");
    expect(router.state.location.search).toBe("?q=zzznomatch");
    expect(await screen.findByText(/No holding matches/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Clear filter" }));
    expect(router.state.location.search).toBe("");
  });

  it("the audit summary strip shows the three cards", async () => {
    serve("full");
    renderApp("/audit");
    for (const name of ["Skill versus luck", "Behavioural bias cost", "Checklist benchmark"]) {
      expect(await screen.findByRole("heading", { name })).toBeInTheDocument();
    }
  });
});
