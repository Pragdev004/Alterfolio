import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { BrokerOut } from "../../shared/api/types";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const ZERODHA: BrokerOut = {
  code: "zerodha", name: "Zerodha (Kite Connect)", auth: "redirect", fields: ["api_key", "api_secret"], history_days: 0,
  limit_text: "Kite Connect returns only today's trades.", setup_text: "Create an app.", setup_url: null, redirect_uri: "http://127.0.0.1:8000/brokers/zerodha/callback",
  configured: true, connected: false, connected_text: null, last_sync_text: null,
  own_app_guide: [], history_url: null, history_text: null, needs_reconnect: true, reconnect_text: "Your Zerodha (Kite Connect) login has expired. Reconnect to keep syncing.",
};
const GROWW: BrokerOut = { ...ZERODHA, code: "groww", name: "Groww", auth: "paste", fields: ["access_token"], reconnect_text: "Your Groww login has expired. Reconnect to keep syncing." };
const brokers = (list: BrokerOut[]) => server.use(http.get("*/brokers", () => HttpResponse.json(list)));

const assign = vi.fn();
beforeEach(() => {
  assign.mockReset();
  vi.stubGlobal("location", { ...window.location, assign });
});
afterEach(() => vi.unstubAllGlobals());

describe("Reconnect banner", () => {
  it("says nothing when no login needs attention", async () => {
    serve("valued");
    brokers([{ ...ZERODHA, needs_reconnect: false, reconnect_text: null }]);
    renderApp("/holdings");
    await screen.findByRole("heading", { level: 1, name: "Holdings" });
    expect(screen.queryByRole("region", { name: /Reconnect/ })).not.toBeInTheDocument();
  });

  it("prints the server's sentence on any screen", async () => {
    serve("valued");
    brokers([ZERODHA]);
    renderApp("/holdings");
    const banner = await screen.findByRole("region", { name: "Reconnect Zerodha (Kite Connect)" });
    expect(banner).toHaveTextContent(ZERODHA.reconnect_text!);
  });

  it("one click starts the broker's own login and sends the browser there", async () => {
    serve("valued");
    brokers([ZERODHA]);
    server.use(http.post("*/brokers/zerodha/connect", () => HttpResponse.json({ kind: "redirect", url: "https://kite.example/login?state=s1" })));
    renderApp("/holdings");
    await userEvent.click(await screen.findByRole("button", { name: "Reconnect" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("https://kite.example/login?state=s1"));
  });

  it("says why when the server cannot start the login, and goes nowhere", async () => {
    serve("valued");
    brokers([ZERODHA]);
    server.use(http.post("*/brokers/zerodha/connect", () => HttpResponse.json({ detail: { code: "not_configured", message: "This server has no registered app for this broker yet." } }, { status: 409 })));
    renderApp("/holdings");
    await userEvent.click(await screen.findByRole("button", { name: "Reconnect" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("no registered app");
    expect(assign).not.toHaveBeenCalled();
  });

  it("a token broker opens the dialog instead of redirecting", async () => {
    serve("valued");
    brokers([GROWW]);
    renderApp("/holdings");
    await userEvent.click(await screen.findByRole("button", { name: "Reconnect" }));
    expect(await screen.findByRole("dialog", { name: "Connect a broker" })).toBeInTheDocument();
    expect(assign).not.toHaveBeenCalled();
  });

  it("Later hides it until the app is opened again", async () => {
    serve("valued");
    brokers([ZERODHA]);
    renderApp("/holdings");
    await userEvent.click(await screen.findByRole("button", { name: "Later" }));
    expect(screen.queryByRole("region", { name: /Reconnect/ })).not.toBeInTheDocument();
  });
});
