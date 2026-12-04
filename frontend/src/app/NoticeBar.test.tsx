import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedStatusGaps } from "../test/fixtures";
import { serve } from "../test/handlers";
import { renderApp } from "../test/render";
import { server } from "../test/server";

const bar = () => screen.findByRole("region", { name: "Ledger notice" });

describe("notice bar", () => {
  it("appears over the page when the app opens, with one sentence from the server's facts", async () => {
    serve("valued");
    server.use(http.get("*/imports/status", () => HttpResponse.json(recordedStatusGaps)));
    renderApp("/overview");
    const b = await bar();
    const sentence = within(b).getByText(/^Your ledger holds \d+ trades?;/);
    expect(sentence.textContent).toMatch(/missing from your history/);
    expect(sentence.textContent).not.toMatch(/\b(buy|sell|should|recommend)\b/i);
    expect(within(b).getByRole("link", { name: "See the timeline" })).toHaveAttribute("href", "/overview#coverage");
  });

  it("shows on any screen, not only Overview", async () => {
    serve("valued");
    renderApp("/holdings");
    expect(await bar()).toBeInTheDocument();
  });

  it("closes with its button, and moving to another screen does not bring it back", async () => {
    serve("valued");
    renderApp("/overview");
    const b = await bar();
    await userEvent.click(within(b).getByRole("button", { name: "Dismiss notification" }));
    expect(screen.queryByRole("region", { name: "Ledger notice" })).toBeNull();
    await userEvent.click(screen.getByRole("link", { name: "Holdings & Habits" }));
    await screen.findByRole("heading", { level: 1, name: "Holdings" }).catch(() => undefined);
    expect(screen.queryByRole("region", { name: "Ledger notice" })).toBeNull();
  });

  it("comes back the next time the app is opened", async () => {
    serve("valued");
    const first = renderApp("/overview");
    await userEvent.click(within(await bar()).getByRole("button", { name: "Dismiss notification" }));
    first.unmount();
    renderApp("/overview");
    expect(await bar()).toBeInTheDocument();
  });

  it("an empty ledger gets a short invitation, not numbers", async () => {
    serve("empty");
    renderApp("/overview");
    expect(await within(await bar()).findByText(/^Your ledger is empty\./)).toBeInTheDocument();
  });
});
