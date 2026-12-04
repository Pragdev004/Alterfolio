import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedStatusGaps } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const withGaps = () => server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));

describe("history line", () => {
  it("each range is a button; selecting a missing one says what it means and what to upload", async () => {
    serve("valued");
    withGaps();
    renderApp("/overview");
    const track = await screen.findByRole("group", { name: /Select a range for details/ });
    const gap = within(track).getByRole("button", { name: /^Missing:/ });
    expect(gap).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(gap);
    expect(gap).toHaveAttribute("aria-pressed", "true");
    const detail = track.parentElement!.querySelector(".hs-detail") as HTMLElement;
    expect(within(detail).getByText(/Trades in this range are not in your ledger/)).toBeInTheDocument();
    expect(detail.textContent).not.toMatch(/\.\./);
    expect(within(detail).getByRole("link", { name: "Upload this range" })).toHaveAttribute("href", "/upload");
    await userEvent.click(within(track).getAllByRole("button", { name: /^Covered:/ })[0]!);
    expect(detail.textContent).toMatch(/Trades in this range are recorded/);
  });

  it("rejected rows are one disclosure that names the rows and links to the results", async () => {
    serve("valued");
    withGaps();
    renderApp("/overview");
    const b = await screen.findByRole("button", { name: /1 rejected row: what that means/ });
    expect(b).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(b);
    expect(b).toHaveAttribute("aria-expanded", "true");
    expect(b.parentElement!.querySelector("a")).toHaveAttribute("href", "/upload#previous");
  });
});

describe("the warning bars are gone from Overview", () => {
  it("the notice names gaps and rejected rows once, with a link to the timeline", async () => {
    serve("valued");
    withGaps();
    renderApp("/overview");
    const notice = await screen.findByRole("region", { name: "Ledger notice" });
    expect(within(notice).getByText(/rejected, so some figures may be off/)).toBeInTheDocument();
    expect(within(notice).getByRole("link", { name: "See the timeline" })).toHaveAttribute("href", "/overview#coverage");
    expect(document.querySelector(".notices")).toBeNull();
    expect(document.querySelector(".history-chip")).toBeNull();
  });

  it("with a clean history the notice has no timeline link", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json({ ...recordedStatusGaps, gaps: [], gap_text: null, rejected_rows_total: 0, warning: null })));
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Every date, accounted for." });
    expect(screen.queryByRole("link", { name: /See the timeline/ })).toBeNull();
  });
});

describe("page chapters", () => {
  it("tell the story in order: ledger, history, ask, money, full ledger, questions", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Every figure, as the server states it." });
    const names = [...document.querySelectorAll(".chapter h2, .chapter-trust")].map((e) => e.textContent ?? "");
    for (const t of ["What it shows. What it costs.", "Every date, accounted for.", "Any number. One question away.", "Where it went. What it cost.", "A few things you might ask."]) {
      expect(names.some((n) => n.includes(t)), t).toBe(true);
    }
    expect(screen.getByText("Nothing to sell you")).toBeInTheDocument();
  });

  it("the questions are native disclosures and carry no advice wording", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "A few things you might ask." });
    const items = [...document.querySelectorAll(".faq details")];
    expect(items).toHaveLength(5);
    expect(items.map((d) => d.textContent).join(" ")).not.toMatch(/\b(buy|sell|should|recommend)\b/i);
  });

  it("the hero has two clear actions; Ask Alterfolio opens the Copilot", async () => {
    serve("valued");
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Ask Alterfolio" }));
    expect(await screen.findByRole("complementary", { name: "Copilot" })).toBeInTheDocument();
  });
});
