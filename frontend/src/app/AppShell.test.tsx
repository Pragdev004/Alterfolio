import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { http, HttpResponse } from "msw";

import { recordedCharges } from "../test/fixtures";
import { server } from "../test/server";
import { serve } from "../test/handlers";
import { renderApp } from "../test/render";

beforeEach(() => window.localStorage.clear());

describe("app shell: four destinations and the Copilot drawer", () => {
  it("has exactly four destinations in the rail, plus the brand link", () => {
    serve("full");
    renderApp("/overview");
    const rail = screen.getByRole("navigation", { name: "Screens" });
    expect(["Overview", "Holdings & Habits", "Statements & Privacy", "Add Trades"].map((n) => within(rail).getByRole("link", { name: n }))).toHaveLength(4);
    expect(within(rail).getAllByRole("link")).toHaveLength(5); // the four destinations and the Alterfolio home mark
    expect(within(rail).getByRole("link", { name: "Overview" })).toHaveAttribute("aria-current", "page");
  });

  it("keeps every old URL and marks the destination that holds it", () => {
    serve("full");
    renderApp("/trips");
    const rail = screen.getByRole("navigation", { name: "Screens" });
    expect(within(rail).getByRole("link", { name: "Holdings & Habits" })).toHaveAttribute("aria-current", "page");
    const sub = screen.getByRole("navigation", { name: "Holdings & Habits sections" });
    expect(["Holdings", "Trips", "Costs"].map((n) => within(sub).getByRole("link", { name: n }))).toHaveLength(3);
  });

  it("Upload is its own destination, Add Trades", () => {
    serve("full");
    renderApp("/upload");
    expect(within(screen.getByRole("navigation", { name: "Screens" })).getByRole("link", { name: "Add Trades" })).toHaveAttribute("aria-current", "page");
  });

  it("/audit shows the Holdings & Habits screen", () => {
    serve("full");
    renderApp("/audit");
    expect(within(screen.getByRole("navigation", { name: "Screens" })).getByRole("link", { name: "Holdings & Habits" })).toHaveAttribute("aria-current", "page");
  });

  it("the orientation strip says what Alterfolio does, collapses, and remembers the choice", async () => {
    serve("full");
    renderApp("/holdings"); // Overview has its own checklist card instead of this strip
    const strip = screen.getByRole("region", { name: "What Alterfolio does" });
    expect(within(strip).getByText("Portfolio Forensic & Audit Engine")).toBeInTheDocument();
    expect(within(strip).getByText(/True net-of-charges ledger/)).toBeInTheDocument();
    await userEvent.click(within(strip).getByRole("button", { name: "Hide" }));
    expect(within(strip).queryByText(/True net-of-charges ledger/)).toBeNull();
    expect(window.localStorage.getItem("alterfolio.orientation")).toBe("closed");
    expect(within(strip).getByRole("button", { name: "What does Alterfolio do?" })).toHaveAttribute("aria-expanded", "false");
  });

  it("the header shows the rates label from the server, never a made-up one", async () => {
    serve("full");
    server.use(http.get("*/portfolio/charges", () => HttpResponse.json(recordedCharges.estimated)));
    renderApp("/overview");
    expect(await screen.findByText(/VERIFIED RATES · 3 Dec 2026/)).toBeInTheDocument();
  });

  it("the Copilot drawer opens over any screen, holds the Ask screen, and closes again", async () => {
    serve("full");
    renderApp("/trips");
    expect(screen.queryByRole("complementary", { name: "Copilot" })).toBeNull();
    const toggle = screen.getByRole("button", { name: "Ask About Your Numbers" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(toggle);
    const drawer = await screen.findByRole("complementary", { name: "Copilot" });
    expect(await within(drawer).findByLabelText("Your question")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ask About Your Numbers" })).toHaveAttribute("aria-expanded", "true");
    await userEvent.click(screen.getByRole("button", { name: "Ask About Your Numbers" }));
    expect(screen.queryByRole("complementary", { name: "Copilot" })).toBeNull();
  });

  it("g then o and g then s reach Overview and Sources", async () => {
    serve("full");
    const { router } = renderApp("/trips");
    await userEvent.keyboard("go");
    expect(router.state.location.pathname).toBe("/overview");
    await userEvent.keyboard("gs");
    expect(router.state.location.pathname).toBe("/sources");
  });
});

describe("app shell", () => {
  it("has the footer disclaimer and no disclaimer in the rail", async () => {
    serve("full");
    renderApp("/trips");
    const footer = screen.getByRole("contentinfo");
    expect(footer).toHaveTextContent("Educational, not financial advice.");
    expect(footer.closest("main")).toBeNull(); // inside <main> it would not be a landmark in a real browser
    expect(screen.getByRole("navigation", { name: "Screens" })).not.toHaveTextContent("Educational");
  });

  it("g then a letter jumps to a screen", async () => {
    serve("full");
    const { router } = renderApp("/trips");
    await userEvent.keyboard("gu");
    expect(router.state.location.pathname).toBe("/upload");
    await userEvent.keyboard("gc");
    expect(router.state.location.pathname).toBe("/costs");
  });

  it("the setting turns the shortcuts off, and the choice is remembered", async () => {
    serve("full");
    const { router } = renderApp("/trips");
    await userEvent.click(screen.getByRole("checkbox", { name: /Keyboard shortcuts/ }));
    await userEvent.keyboard("gu");
    expect(router.state.location.pathname).toBe("/trips");
    expect(window.localStorage.getItem("alterfolio.gShortcuts")).toBe("off");
  });

  it("the shortcuts stay off on the next visit", async () => {
    window.localStorage.setItem("alterfolio.gShortcuts", "off");
    serve("full");
    const { router } = renderApp("/trips");
    expect(screen.getByRole("checkbox", { name: /Keyboard shortcuts/ })).not.toBeChecked();
    await userEvent.keyboard("ga");
    expect(router.state.location.pathname).toBe("/trips");
  });

  it("typing in a field never triggers a shortcut", async () => {
    const { router } = renderApp("/ask");
    serve("full");
    await userEvent.type(await screen.findByLabelText("Your question"), "gu");
    expect(router.state.location.pathname).toBe("/ask");
  });

  it("serves html with lang en-IN", async () => {
    const { readFileSync } = await import("node:fs");
    expect(readFileSync("index.html", "utf8")).toContain('<html lang="en-IN">');
  });
});
