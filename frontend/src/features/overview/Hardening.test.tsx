import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";

describe("hardening from the audit", () => {
  it("text that is not drawn holds nothing you can tab to", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Where it went. What it cost." });
    const quiet = [...document.querySelectorAll(".plain-quiet")];
    expect(quiet.length).toBeGreaterThan(0);
    for (const p of quiet) expect(p.querySelectorAll("button, a[href], [tabindex]").length).toBe(0);
  });

  it("the check ticks do not borrow the n/a label's padding, so the page cannot be pushed wide", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "Where it went. What it cost." });
    expect(document.querySelector(".tick.na")).toBeNull();
    for (const t of document.querySelectorAll(".ticks .tick")) expect(t.className).toMatch(/tick (ok|flag|off)/);
  });

  it("chart legends are lists, not tab stops", async () => {
    serve("valued");
    renderApp("/overview");
    await screen.findByRole("heading", { name: "What you hold" });
    expect(document.querySelectorAll(".legend-list li[tabindex]").length).toBe(0);
  });
});
