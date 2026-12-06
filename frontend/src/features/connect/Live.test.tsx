import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import type { BrokerOut } from "../../shared/api/types";
import { scenarios } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const ZERODHA: BrokerOut = {
  code: "zerodha", name: "Zerodha (Kite Connect)", auth: "redirect", fields: ["api_key", "api_secret"], history_days: 0,
  limit_text: "Kite Connect returns only today's trades.", setup_text: "Create an app.", setup_url: null, redirect_uri: "http://127.0.0.1:8000/brokers/zerodha/callback",
  configured: true, connected: true, connected_text: "Authorised 7 Dec 2026, 09:20 IST", last_sync_text: "Last sync 7 Dec 2026, 09:21 IST: 1 new trade added.",
  own_app_guide: [], history_url: "https://console.zerodha.com/reports/tradebook",
  history_text: "Kite returns only today's trades. For your full history, download the Tradebook once from Console, then upload the file on the Upload screen.",
  needs_reconnect: false, reconnect_text: null,
};
const brokers = (list: BrokerOut[]) => server.use(http.get("*/brokers", () => HttpResponse.json(list)));

describe("History step", () => {
  it("shows the server's words, the broker's tradebook page and a link to Upload once the broker is connected", async () => {
    serve("valued");
    brokers([ZERODHA]);
    renderApp("/sources");
    const note = await screen.findByRole("note", { name: "Your older Zerodha (Kite Connect) trades" });
    expect(note).toHaveTextContent(ZERODHA.history_text!);
    expect(screen.getByRole("link", { name: "Open the Zerodha tradebook page" })).toHaveAttribute("href", "https://console.zerodha.com/reports/tradebook");
    expect(screen.getByRole("link", { name: "Go to Upload" })).toHaveAttribute("href", "/upload");
  });

  it("opens the broker's page in a new tab without handing it the opener", async () => {
    serve("valued");
    brokers([ZERODHA]);
    renderApp("/sources");
    const link = await screen.findByRole("link", { name: "Open the Zerodha tradebook page" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("says nothing for a broker with no history step, and nothing before it is connected", async () => {
    serve("valued");
    brokers([{ ...ZERODHA, history_text: null, history_url: null }, { ...ZERODHA, code: "other", name: "Other", connected: false }]);
    renderApp("/sources");
    await screen.findByText("Other");
    expect(screen.queryByRole("note", { name: /older/ })).not.toBeInTheDocument();
  });
});

describe("Live ledger", () => {
  it("refetches the figures when a broker's last sync changes, not before", async () => {
    let summaryCalls = 0;
    let sync = ZERODHA.last_sync_text;
    serve("valued");
    server.use(
      http.get("*/brokers", () => HttpResponse.json([{ ...ZERODHA, last_sync_text: sync }])),
      http.get("*/portfolio/summary", () => { summaryCalls += 1; return HttpResponse.json(scenarios.valued.summary); }),
    );
    const { client } = renderApp("/holdings");
    await screen.findByLabelText("Price freshness");
    await waitFor(() => expect(summaryCalls).toBe(1));

    await client.invalidateQueries({ queryKey: ["brokers"] }); // a poll that sees the same sentence: nothing to refetch
    await new Promise((r) => setTimeout(r, 300));
    expect(summaryCalls).toBe(1);

    sync = "Last sync 7 Dec 2026, 09:22 IST: 2 new trades added.";
    await client.invalidateQueries({ queryKey: ["brokers"] });
    await waitFor(() => expect(summaryCalls).toBe(2));
  });
});
