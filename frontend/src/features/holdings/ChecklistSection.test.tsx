import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const check = (id: string, label: string, status: string, reason = "", metrics: object[] = []) => ({ id, label, status, reason, metrics, evidence: [] });
const holding = {
  symbol: "TEST1", isin: "INE000T01010", name: "Test One Ltd", has_statements: true,
  summary: { passed: 8, flagged: 1, unavailable: 4, text: "8 passed, 1 flagged, 4 unavailable" },
  notes: ["Some filing dates are assumed (period end plus a fixed lag), not published by the exchange."],
  citations: [{ doc_id: "TEST1:ANNUAL:2026-03-31", period_end_display: "31 Mar 2026", filing_date_display: "29 Jun 2026", basis: "ASSUMED_LAG", basis_text: "filing date assumed (period end plus a fixed lag), not published" }],
  copilot_question: "Audit the fundamentals of TEST1: what do its reported statements show, and what is flagged?",
  groups: [
    { id: "GRAHAM", label: "Balance-sheet safety (Graham)", checks: [
      check("earnings_streak", "Profit every year", "PASS"),
      check("debt_to_equity", "Debt to equity", "FLAG", "", [{ name: "debt_to_equity", label: "Debt to equity", value: "1.5", display: "1.50×" }]),
    ] },
    { id: "BUFFETT", label: "Cash and capital quality (Buffett)", checks: [check("owner_earnings", "Owner earnings (profit + depreciation - capex)", "UNAVAILABLE", "capex is not in the ingested statements")] },
    { id: "GOVERNANCE", label: "Governance and red flags", checks: [check("promoter_pledge", "Promoter pledge", "UNAVAILABLE", "promoter pledge is not ingested")] },
    { id: "POSITION", label: "Your position", checks: [] },
  ],
};
const page = (holdings: object[], empty = "") => ({
  as_of: "2026-11-30", as_of_display: "30 Nov 2026", disclaimer: "These are review triggers computed from reported statements: conventions, not a verdict on the business, a valuation or a forecast.",
  benchmark_text: "No verified 10-year G-Sec yield is configured, so the earnings-yield check is unavailable.", holdings, empty_text: empty,
});
const serveAudit = (body: object) => server.use(http.get("*/api/fundamentals/audit", () => HttpResponse.json(body)));

describe("Business and cash quality checklist on Holdings", () => {
  it("shows pills for PASS, FLAG and UNAVAILABLE with the server's text, reasons and citations", async () => {
    serve("valued");
    serveAudit(page([holding]));
    renderApp("/holdings");
    await screen.findByText("8 passed, 1 flagged, 4 unavailable");
    const section = screen.getByRole("heading", { name: /Business and cash quality/ }).closest("section")!;
    expect(section).toHaveTextContent("review triggers");
    expect(section).toHaveTextContent("No verified 10-year G-Sec yield is configured");
    const card = within(section).getByText("8 passed, 1 flagged, 4 unavailable").closest("details")!;
    await userEvent.click(card.querySelector("summary")!);
    expect(within(card).getByText("PASS")).toBeInTheDocument();
    expect(within(card).getByText("FLAG")).toBeInTheDocument();
    expect(within(card).getAllByText("UNAVAILABLE")).toHaveLength(2);
    expect(card).toHaveTextContent("Debt to equity: 1.50×");  // shown exactly as the server sent it
    expect(card).toHaveTextContent("capex is not in the ingested statements");
    expect(card).toHaveTextContent("TEST1:ANNUAL:2026-03-31 · year ended 31 Mar 2026 · public from 29 Jun 2026 · filing date assumed");
    expect(card).toHaveTextContent("Some filing dates are assumed");
  });

  it("each group is a labelled region", async () => {
    serve("valued");
    serveAudit(page([holding]));
    renderApp("/holdings");
    await screen.findByText("8 passed, 1 flagged, 4 unavailable");
    for (const g of ["Balance-sheet safety (Graham)", "Cash and capital quality (Buffett)", "Governance and red flags", "Your position"]) {
      expect(screen.getByRole("region", { name: g, hidden: true })).toBeInTheDocument();
    }
  });

  it("the Copilot button opens the drawer with the researcher, that holding and the question already filled in", async () => {
    serve("valued");
    serveAudit(page([holding]));
    renderApp("/holdings");
    await userEvent.click((await screen.findByText("8 passed, 1 flagged, 4 unavailable")).closest("summary")!);
    await userEvent.click(screen.getByRole("button", { name: "Audit fundamentals in Copilot" }));
    const drawer = await screen.findByRole("complementary", { name: "Copilot" });
    expect(within(drawer).getByLabelText("Your question")).toHaveValue(holding.copilot_question);
    expect(within(drawer).getByLabelText("Tool")).toHaveValue("fundamental_researcher");
    expect(within(drawer).getByLabelText("Holding ISIN")).toHaveValue("INE000T01010");
    expect(within(drawer).getByRole("tab", { name: "Ask" })).toHaveAttribute("aria-selected", "true");
  });

  it("a holding with no statements says so in words", async () => {
    serve("valued");
    serveAudit(page([{ ...holding, has_statements: false, summary: { passed: 0, flagged: 0, unavailable: 12, text: "No verified filings ingested for this ISIN yet" }, citations: [] }]));
    renderApp("/holdings");
    expect(await screen.findByText("No verified filings ingested for this ISIN yet")).toBeInTheDocument();
  });

  it("an empty day shows the server's sentence", async () => {
    serve("valued");
    serveAudit(page([], "You hold nothing on this day, so there is nothing to check."));
    renderApp("/holdings");
    expect(await screen.findByText(/nothing to check/)).toBeInTheDocument();
  });

  it("a failed request is an error with a retry, not a blank section", async () => {
    serve("valued");
    server.use(http.get("*/api/fundamentals/audit", () => HttpResponse.json({ detail: "boom" }, { status: 500 })));
    renderApp("/holdings");
    const section = (await screen.findByRole("heading", { name: /Business and cash quality/ })).closest("section")!;
    await waitFor(() => expect(within(section).getByRole("alert")).toBeInTheDocument());
  });
});
