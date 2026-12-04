import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { along, histogram, spread, splitAtZero, worstBelowZero } from "../../shared/ui/geometry";
import { scenarios } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";

describe("trip chart geometry", () => {
  it("places values between the lowest and the highest and finds zero", () => {
    const s = spread(["-0.2", "0", "0.1", null]);
    expect(s.pos[0]).toBe(0);
    expect(s.pos[2]).toBe(1);
    expect(s.pos[3]).toBeNull();
    expect(s.zero).toBeCloseTo(2 / 3);
    expect(s.allNegative).toBe(false);
    expect(spread(["-0.3", "-0.1"]).allNegative).toBe(true);
    expect(spread(["-0.3", "-0.1"]).zero).toBeNull();
  });

  it("counts trips per bin without losing any", () => {
    const counts = histogram([0, 0.1, 0.5, 1, null], 4);
    expect(counts).toEqual([2, 0, 1, 1]);
  });

  it("splits at zero and ranks the biggest losses first", () => {
    expect(splitAtZero(["-1", "0", "2", null])).toEqual({ below: 1, atOrAbove: 2 });
    expect(worstBelowZero(["-0.1", "0.2", "-0.5", null, "-0.3"], 2)).toEqual([2, 4]);
    expect(worstBelowZero(["0.1", "0.2"], 5)).toEqual([]);
  });

  it("puts dates on a 0..1 line", () => {
    expect(along(["2026-01-01", "2026-01-11", "2026-01-21"])).toEqual([0, 0.5, 1]);
  });
});

describe("Where trades went wrong (Holdings & Habits)", () => {
  const trips = scenarios.full.trips.trips;
  const withReturn = trips.filter((t) => t.actual_return.value !== null);
  const losers = withReturn.filter((t) => Number(t.actual_return.value) < 0); // test-side check only

  it("draws every closed trip as a histogram that names how many lost", async () => {
    serve("full");
    renderApp("/holdings");
    const card = (await screen.findByRole("heading", { name: "Where trades went wrong" })).closest("section")!;
    const hist = await within(card).findByRole("img", { name: /Returns of \d+ closed trips/ });
    expect(hist).toHaveAccessibleName(new RegExp(`Returns of ${withReturn.length} closed trips`));
    expect(hist).toHaveAccessibleName(new RegExp(`${losers.length} lost`));
    expect(hist.querySelectorAll(".hist-bar").length).toBeGreaterThan(0);
  });

  it("shows when they went wrong, with the worst trips as links to the trip", async () => {
    serve("full");
    renderApp("/holdings");
    const card = (await screen.findByRole("heading", { name: "Where trades went wrong" })).closest("section")!;
    const chart = await within(card).findByRole("group", { name: /Each closed trip by close date/ });
    const links = within(chart).getAllByRole("link");
    expect(links.length).toBeLessThanOrEqual(8);
    expect(links.length).toBeGreaterThan(0);
    expect(links[0]!.getAttribute("href")).toMatch(/^\/trips\//);
  });

  it("lists the biggest losers first, each linking to its trip, and says how to see more", async () => {
    serve("full");
    renderApp("/holdings");
    const card = (await screen.findByRole("heading", { name: "Where trades went wrong" })).closest("section")!;
    await within(card).findByRole("heading", { name: "The trips that cost the most" });
    const list = card.querySelector(".trouble-list") as HTMLElement;
    const rows = within(list).getAllByRole("listitem");
    expect(rows.length).toBe(Math.min(losers.length, 10));
    const worst = [...losers].sort((a, b) => Number(a.actual_return.value) - Number(b.actual_return.value))[0]!;
    const first = within(rows[0]!).getByRole("link");
    expect(first.getAttribute("href")).toBe(`/trips/${encodeURIComponent(worst.trip_id)}`);
    expect(first).toHaveTextContent(worst.symbol);
    expect(within(card).getByRole("link", { name: "All trips" })).toHaveAttribute("href", "/trips");
  });

  it("with no closed trips it says so instead of drawing an empty chart", async () => {
    serve("empty");
    renderApp("/holdings");
    const card = (await screen.findByRole("heading", { name: "Where trades went wrong" })).closest("section")!;
    expect(await within(card).findByText(/No position has been fully sold yet/)).toBeInTheDocument();
  });

  it("Overview has a small version that opens this section", async () => {
    serve("full");
    renderApp("/overview");
    const tile = (await screen.findByRole("heading", { name: "How trips ended" })).closest("section")!;
    expect(await within(tile).findByRole("img", { name: /Returns of \d+ closed trips/ })).toBeInTheDocument();
    expect(within(tile).getByRole("link", { name: "Open trips" })).toHaveAttribute("href", "/holdings#trouble");
  });
});

describe("closing the Copilot", () => {
  it("has a Close button, Escape closes it, and the rail button is reachable again", async () => {
    serve("valued");
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Ask About Your Numbers" }));
    const drawer = await screen.findByRole("complementary", { name: "Copilot" });
    await userEvent.click(within(drawer).getByRole("button", { name: "Close Copilot" }));
    expect(screen.queryByRole("complementary", { name: "Copilot" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Ask About Your Numbers" }));
    expect(await screen.findByRole("complementary", { name: "Copilot" })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("complementary", { name: "Copilot" })).toBeNull();
  });
});
