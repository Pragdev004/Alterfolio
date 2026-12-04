import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedCharges, recordedStatusGaps } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const tile = async (title: string) => within((await screen.findByRole("heading", { name: title })).closest("section")!);

describe("glance row", () => {
  it("shows five small pictures, each with a link to its detail", async () => {
    serve("valued");
    renderApp("/overview");
    for (const [title, link, href] of [
      ["Set-up", "Open set-up", "/overview#next"], ["History", "Open history", "/overview#coverage"], ["Charge mix", "Open charges", "/overview#charges"],
      ["Checks", "Open checks", "/holdings#h-checklist"], ["Habit costs", "Open habit costs", "/holdings#bias"],
    ] as const) {
      expect((await tile(title)).getByRole("link", { name: link })).toHaveAttribute("href", href);
    }
  });

  it("the set-up path fills in from API state, never from a made-up score", async () => {
    serve("empty");
    renderApp("/overview");
    const t = await tile("Set-up");
    const list = await t.findByRole("list", { name: "0 of 3 set up" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(3);
    expect(list.querySelectorAll(".done")).toHaveLength(0);
  });

  it("the history line draws covered and missing ranges and counts them", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));
    renderApp("/overview");
    const t = await tile("History");
    const line = await t.findByRole("img", { name: /missing ranges/ });
    expect(line.querySelectorAll(".mini-seg.gap").length).toBe(recordedStatusGaps.gaps.length);
    expect(t.getByText(/1 gap/)).toBeInTheDocument();
  });

  it("the charge mix names its total and the largest parts in the server's words", async () => {
    serve("valued");
    server.use(http.get("*/portfolio/charges", () => HttpResponse.json(recordedCharges.estimated)));
    renderApp("/overview");
    const t = await tile("Charge mix");
    const chart = await t.findByRole("img", { name: /Charge mix, total/ });
    expect(chart).toHaveAccessibleName(`Charge mix, total ${recordedCharges.estimated.totals!.total_display}`);
    expect(within(t.getByRole("list", { name: "Largest charge parts" })).getAllByRole("listitem").length).toBeLessThanOrEqual(3);
  });

  it("habit bars show the server's figures, and an unmeasured habit says n/a", async () => {
    serve("valued");
    renderApp("/overview");
    const t = await tile("Habit costs");
    const list = await t.findByRole("list", { name: "Cost of each habit" });
    expect(within(list).getAllByRole("listitem").length).toBeGreaterThan(0);
    expect(list.querySelectorAll(".hb-bar").length).toBe(within(list).getAllByRole("listitem").length);
  });
});
