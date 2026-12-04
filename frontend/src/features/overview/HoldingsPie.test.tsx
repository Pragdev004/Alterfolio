import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { scenarios } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";

const card = async () => within((await screen.findByRole("heading", { name: "What you hold" })).closest("section")!);

describe("what you hold, as a pie", () => {
  it("draws one slice per holding with the server's total in the middle and every holding in the legend", async () => {
    serve("valued");
    renderApp("/overview");
    const c = await card();
    const summary = scenarios.valued.summary!;
    const chart = await c.findByRole("img", { name: /What you hold by market value/ });
    expect(chart).toHaveAccessibleName(new RegExp(`total ${summary.total_market_value_display.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`));
    expect(chart.querySelectorAll("circle.seg").length).toBe(summary.holdings.filter((h) => h.market_value !== null).length);
    const legend = c.getByRole("list", { name: "Holdings by size" });
    for (const h of summary.holdings.filter((x) => x.market_value !== null)) {
      expect(within(legend).getByText(h.market_value_display)).toBeInTheDocument();
    }
    expect(chart.querySelector(".donut-center .v")?.textContent).toBe(summary.total_market_value_display);
  });

  it("can be sized by what you paid instead, using the server's invested figures", async () => {
    serve("valued");
    renderApp("/overview");
    const c = await card();
    await c.findByRole("img", { name: /by market value/ });
    await userEvent.click(c.getByRole("button", { name: "Amount invested" }));
    const chart = await c.findByRole("img", { name: /by amount invested/ });
    expect(chart.querySelector(".donut-center .v")?.textContent).toBe(scenarios.valued.summary!.total_invested_display);
    expect(c.getByRole("button", { name: "Amount invested" })).toHaveAttribute("aria-pressed", "true");
  });

  it("holdings with no price are named as left out, never guessed", async () => {
    serve("holdings");
    renderApp("/overview");
    const c = await card();
    const unpriced = scenarios.holdings.summary!.holdings.filter((h) => h.market_value === null).length;
    if (unpriced > 0) expect(await c.findByText(new RegExp(`${unpriced} holdings? ha(s|ve) no price`))).toBeInTheDocument();
    else expect(await c.findByRole("img", { name: /What you hold/ })).toBeInTheDocument();
  });

  it("with nothing held it says so and offers the next step", async () => {
    serve("empty");
    renderApp("/overview");
    const c = await card();
    expect(await c.findByText("You hold nothing yet.")).toBeInTheDocument();
    expect(c.getByRole("link", { name: "Add trades" })).toHaveAttribute("href", "/upload");
  });

  it("hovering or focusing a legend row puts that holding in the middle", async () => {
    serve("valued");
    renderApp("/overview");
    const c = await card();
    const legend = await c.findByRole("list", { name: "Holdings by size" });
    const row = within(legend).getAllByRole("listitem")[0]!;
    await userEvent.hover(row);
    const chart = c.getByRole("img", { name: /What you hold/ });
    expect(chart.querySelector(".donut-center .k")?.textContent).toBe(row.querySelectorAll("span")[1]?.textContent);
  });
});
