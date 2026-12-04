import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedStatusGaps } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const ADVICE = /\b(buy|sell|should|recommend)\b/i;

describe("plain-word narrative", () => {
  it("is one sentence built from server facts, with no score and no advice wording", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));
    renderApp("/overview");
    const p = await screen.findByText(/^Your ledger holds \d+ trades?;/);
    expect(p).toHaveClass("brief");
    expect(p.textContent).toMatch(/missing from your history/);
    expect(p.textContent).not.toMatch(ADVICE);
    expect(p.textContent).not.toMatch(/score|grade/i);
  });

  it("an empty ledger says so and points to the first step", async () => {
    serve("empty");
    renderApp("/overview");
    expect(await screen.findByText(/^Your ledger is empty\./)).toBeInTheDocument();
  });
});

describe("insight rows", () => {
  it("show a status word and open to the evidence", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));
    renderApp("/overview");
    const link = await screen.findByRole("link", { name: "Upload missing CSVs" });
    const row = link.closest("li")!;
    expect(within(row).getByText("To do")).toBeInTheDocument();
    const summary = row.querySelector("summary") as HTMLElement;
    expect(row.querySelector("details")).not.toHaveAttribute("open");
    expect(summary.tagName).toBe("SUMMARY"); // a native summary: Enter and Space open it in a browser, no script needed
    await userEvent.click(summary);
    expect(row.querySelector("details")).toHaveAttribute("open");
    expect(row.querySelector(".ins-evidence")).not.toBeNull();
  });
});

describe("ask about this", () => {
  it("opens the Copilot with the card pinned and two starters; nothing is sent until Ask", async () => {
    serve("valued");
    let asked = 0;
    server.use(http.post("*/api/copilot/ask", () => { asked += 1; return HttpResponse.json({}); }));
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Ask about Statutory charges" }));
    const pin = await screen.findByRole("group", { name: "Pinned context" });
    expect(within(pin).getByText(/About: Statutory charges/)).toBeInTheDocument();
    const starters = within(pin).getAllByRole("button").filter((b) => !/Remove pinned/.test(b.getAttribute("aria-label") ?? ""));
    expect(starters).toHaveLength(2);
    await userEvent.click(starters[0]!);
    expect((screen.getByLabelText("Your question") as HTMLTextAreaElement).value).toBe(starters[0]!.textContent);
    expect(asked).toBe(0);
    await userEvent.click(within(pin).getByRole("button", { name: "Remove pinned context: Statutory charges" }));
    expect(screen.queryByRole("group", { name: "Pinned context" })).toBeNull();
  });

  it("the drawer carries the trust line and its method notes", async () => {
    serve("valued");
    renderApp("/overview");
    await userEvent.click(await screen.findByRole("button", { name: "Ask About Your Numbers" }));
    const drawer = await screen.findByRole("complementary", { name: "Copilot" });
    expect(within(drawer).getByText("Educational, not advice. Numbers come only from your ledger.")).toBeInTheDocument();
    expect(within(drawer).getByText("How numbers are made")).toBeInTheDocument();
  });
});

describe("motion switch", () => {
  it("flips reduced motion on the profile and reports its state", async () => {
    serve("valued");
    renderApp("/overview");
    const b = await screen.findByRole("button", { name: "Motion: on" });
    expect(b).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(b);
    expect(await screen.findByRole("button", { name: "Motion: reduced" })).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement.dataset.motion).toBe("reduce");
  });
});

describe("calm failure screens", () => {
  it("not found explains itself and offers one way back", async () => {
    serve("valued");
    renderApp("/nowhere");
    expect(await screen.findByRole("heading", { name: "There is nothing at this address." })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Overview" })).toHaveAttribute("href", "/overview");
  });

  it("an unreachable server shows the offline screen with a retry", async () => {
    serve("valued");
    server.use(http.get("*/overview", () => HttpResponse.error()));
    renderApp("/overview");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByText("Cannot reach the server.")).toBeInTheDocument();
    expect(alert).toHaveClass("state-offline");
    expect(within(alert).getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
