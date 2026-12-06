import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { GLOSSARY } from "../../shared/glossary";
import { recordedCard, recordedOverview } from "../../test/fixtures";
import { serveAuth, signedIn } from "../../test/authHandlers";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const saved = vi.hoisted(() => ({ render: vi.fn(), download: vi.fn() }));
vi.mock("../../shared/card", () => ({ renderCardPng: saved.render, downloadBlob: saved.download }));

beforeEach(() => {
  saved.render.mockReset().mockResolvedValue(new Blob(["png"]));
  saved.download.mockReset();
});

const useOverview = (o: object) => server.use(http.get("*/overview", () => HttpResponse.json(o)));

describe("Overview", () => {
  it("refetches on the pace the server asks for, so the totals follow the prices", async () => {
    let calls = 0;
    serve("valued");
    server.use(http.get("*/overview", () => {
      calls += 1;
      return HttpResponse.json({ ...recordedOverview.valued, refresh_after_seconds: 1 });
    }));
    renderApp("/overview");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    await waitFor(() => expect(calls).toBeGreaterThanOrEqual(2), { timeout: 4000 });
  });

  it("is where a signed-in user's app opens (a visitor meets the landing page, see Landing.test.tsx)", async () => {
    serve("valued");
    serveAuth({ me: signedIn() });
    const { router } = renderApp("/");
    await screen.findByRole("heading", { level: 1, name: "Overview" });
    expect(router.state.location.pathname).toBe("/overview");
  });

  it("the detail rows use plain labels", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: /Trading cashflow/ });
    const labels = ["Money in from sales", "Money out for purchases", "Net money in or out", "Profit you locked in, before charges", "Profit you locked in, after estimated charges", "Profit on paper"];
    for (const label of labels) {
      expect(screen.getAllByText((_, el) => el?.tagName === "DT" && el.textContent === label).length, label).toBeGreaterThan(0);
    }
    expect(screen.queryByText("Credits (sells)")).toBeNull();
  });

  it("an incomplete valuation offers one next step: refresh the prices", async () => {
    serve("valued");
    let calls = 0;
    server.use(http.get("*/overview", () => { calls += 1; return HttpResponse.json({ ...recordedOverview.valued, status: "PARTIAL" }); }));
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Refresh prices" }));
    await waitFor(() => expect(calls).toBe(2));
  });

  it("a complete valuation offers no refresh", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: /Trading cashflow/ });
    expect(screen.queryByRole("button", { name: "Refresh prices" })).toBeNull();
  });

  it("the hard detail labels open a plain definition", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: /Trading cashflow/ });
    const label = screen.getAllByText((_, el) => el?.tagName === "DT" && el.textContent === "Net money in or out")[0]!;
    await userEvent.click(within(label).getByRole("button", { name: "Net money in or out" }));
    expect(screen.getByRole("note")).toHaveTextContent(GLOSSARY.cashflow.text);
  });

  it("shows every figure as the server's display string", async () => {
    serve("valued");
    const o = recordedOverview.valued;
    renderApp("/overview");
    const worth = (await screen.findByRole("heading", { name: /Net worth/ })).closest("section")!;
    expect(within(worth).getAllByText(o.total_assets_display).length).toBeGreaterThan(0); // equal to holdings when no balance is entered
    expect(within(worth).getByText("Holdings at the latest price").closest("div")).toHaveTextContent(o.holdings_value_display);
    const flow = screen.getByRole("heading", { name: /Trading cashflow/ }).closest("section")!;
    expect(flow).toHaveTextContent(o.debits_display);
    expect(flow).toHaveTextContent(o.net_cashflow_display);
  });

  it("liabilities and net worth are Unavailable with the server's reason, never 0", async () => {
    serve("valued");
    const o = recordedOverview.valued;
    renderApp("/overview");
    const worth = (await screen.findByRole("heading", { name: /Net worth/ })).closest("section")!;
    const liabilities = within(worth).getByText("Liabilities").closest("div")!;
    expect(liabilities).toHaveTextContent("Unavailable");
    expect(liabilities).toHaveTextContent(o.liabilities_unavailable_reason!);
    expect(within(worth).getByText("Net worth", { selector: "dt" }).closest("div")).toHaveTextContent("Unavailable");
  });

  it("with typed balances the net worth is the server's figure", async () => {
    serve("valued");
    const o = recordedOverview.withSources;
    useOverview(o);
    renderApp("/overview");
    const worth = (await screen.findByRole("heading", { name: /Net worth/ })).closest("section")!;
    expect(within(worth).getByText("Liabilities").closest("div")).toHaveTextContent(o.liabilities_display);
    expect(within(worth).getByText("Net worth", { selector: "dt" }).closest("div")).toHaveTextContent(o.net_worth_display);
  });

  it("says the freshness and the notes, and warns about stale sources", async () => {
    serve("valued");
    useOverview({ ...recordedOverview.withSources, stale_sources: 2 });
    renderApp("/overview");
    await screen.findByRole("heading", { name: /Net worth/ });
    expect(screen.getByText(new RegExp(recordedOverview.withSources.freshness_text.slice(0, 20)))).toBeInTheDocument();
    expect(screen.getByText(/2 sources have not been updated/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review sources" })).toHaveAttribute("href", "/sources");
    expect(screen.getAllByRole("listitem").some((li) => li.textContent?.includes("Transfers between accounts are not modelled"))).toBe(true);
  });

  it("downloads the audit card from the server's text, locally", async () => {
    serve("valued");
    let fetched = 0;
    server.use(http.get("*/audit/card", () => { fetched += 1; return HttpResponse.json(recordedCard); }));
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Download audit card (PNG)" }));
    await waitFor(() => expect(saved.download).toHaveBeenCalledTimes(1));
    expect(fetched).toBe(1);
    expect(saved.render).toHaveBeenCalledWith(recordedCard);
    expect(saved.download.mock.calls[0]![1]).toBe("alterfolio-audit.png");
    expect(screen.getByText(/names no account, ISIN or PAN, and nothing is uploaded/)).toBeInTheDocument();
  });

  it("a card that cannot be prepared says so and keeps the page", async () => {
    serve("valued");
    saved.render.mockRejectedValue(new Error("no canvas"));
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Download audit card (PNG)" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The card could not be prepared");
    expect(saved.download).not.toHaveBeenCalled();
  });

  it("a failed overview is an error state with a retry, not a blank", async () => {
    serve("valued");
    server.use(http.get("*/overview", () => HttpResponse.json({ detail: "boom" }, { status: 500 })));
    renderApp("/overview");
    expect(await screen.findByRole("button", { name: /Try again|Retry/i })).toBeInTheDocument();
  });
});
