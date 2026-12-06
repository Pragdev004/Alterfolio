import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import type { BrokerOut } from "../../shared/api/types";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const ZERODHA: BrokerOut = {
  code: "zerodha", name: "Zerodha (Kite Connect)", auth: "redirect", fields: ["api_key", "api_secret"], history_days: 0,
  limit_text: "Kite Connect returns only today's trades. Older trades still come from your Console tradebook file.",
  setup_text: "Create a free personal app at developers.kite.trade and set its redirect address to the one shown below.",
  setup_url: "https://developers.kite.trade/apps", redirect_uri: "http://127.0.0.1:8000/brokers/zerodha/callback",
  configured: true, connected: false, connected_text: null, last_sync_text: null, own_app_guide: [], history_url: null, history_text: null, needs_reconnect: false, reconnect_text: null,
};
const UNSET: BrokerOut = { ...ZERODHA, configured: false };
const GROWW: BrokerOut = { ...ZERODHA, code: "groww", name: "Groww", auth: "paste", fields: ["access_token"], setup_url: null, limit_text: "Today's trades only.", setup_text: "Make a token in Groww settings." };

const brokers = (list: BrokerOut[]) => server.use(http.get("*/brokers", () => HttpResponse.json(list)));

describe("connect a broker, three steps", () => {
  it("choose, connect with one click (no key or secret typed), then authorise on the broker's page", async () => {
    serve("valued");
    brokers([ZERODHA, GROWW]);
    const sent: unknown[] = [];
    server.use(http.post("*/brokers/zerodha/connect", async ({ request }) => {
      sent.push(await request.json());
      return HttpResponse.json({ kind: "redirect", url: "https://kite.zerodha.com/connect/login?v=3&api_key=K1" });
    }));
    renderApp("/upload");
    await userEvent.click(await screen.findByRole("button", { name: /Connect a broker instead/ }));
    const dialog = await screen.findByRole("dialog", { name: "Connect a broker" });
    expect(within(dialog).getByRole("list", { name: "Step 1 of 3" })).toBeInTheDocument();
    await userEvent.selectOptions(await within(dialog).findByLabelText("Broker"), "zerodha");
    expect(within(dialog).getByText(/returns only today's trades/)).toBeInTheDocument(); // the limit is stated before connecting
    await userEvent.click(within(dialog).getByRole("button", { name: "Continue" }));

    expect(within(dialog).queryByLabelText("API key")).toBeNull();
    expect(within(dialog).queryByLabelText("API secret")).toBeNull();
    expect(within(dialog).getByText(/You type no key and no secret/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Connect" }));

    const go = await within(dialog).findByRole("link", { name: /Authorise on Zerodha/ });
    expect(go).toHaveAttribute("href", "https://kite.zerodha.com/connect/login?v=3&api_key=K1");
    expect(sent).toEqual([{}]); // nothing sensitive leaves the browser
    expect(within(dialog).getByText(/never sees your password/)).toBeInTheDocument();
    expect(within(dialog).getByRole("list", { name: "Step 3 of 3" })).toBeInTheDocument();
  });

  it("when this server has no registered app, step 2 explains the one-time setup and offers no way to continue", async () => {
    serve("valued");
    brokers([UNSET]);
    renderApp("/upload");
    await userEvent.click(await screen.findByRole("button", { name: /Connect a broker instead/ }));
    const dialog = await screen.findByRole("dialog", { name: "Connect a broker" });
    await userEvent.selectOptions(await within(dialog).findByLabelText("Broker"), "zerodha");
    await userEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    expect(within(dialog).getByText(/One-time setup is still to do/)).toBeInTheDocument();
    expect(within(dialog).getByLabelText("Redirect address to register")).toHaveValue(ZERODHA.redirect_uri);
    expect(within(dialog).getByText(/docs\/broker-app-registration.md/)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Connect" })).toBeDisabled();
    expect(within(dialog).queryByLabelText("API key")).toBeNull();
  });

  it("a rejected connect shows the server's fixed words", async () => {
    serve("valued");
    brokers([ZERODHA]);
    server.use(http.post("*/brokers/zerodha/connect", () => HttpResponse.json({ detail: { code: "bad_credentials", message: "The broker did not accept these details." } }, { status: 502 })));
    renderApp("/upload");
    await userEvent.click(await screen.findByRole("button", { name: /Connect a broker instead/ }));
    const dialog = await screen.findByRole("dialog", { name: "Connect a broker" });
    await userEvent.selectOptions(await within(dialog).findByLabelText("Broker"), "zerodha");
    await userEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Connect" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("The broker did not accept these details.");
  });

  it("a token broker takes a pasted token, then syncs and shows the server's sentence and reasons", async () => {
    serve("valued");
    let connected = false;
    server.use(
      http.get("*/brokers", () => HttpResponse.json([{ ...GROWW, connected, connected_text: connected ? "Authorised 4 Dec 2026, 14:05 IST" : null }])),
      http.post("*/brokers/groww/token", () => { connected = true; return HttpResponse.json({ ...GROWW, connected: true, connected_text: "Authorised 4 Dec 2026, 14:05 IST" }); }),
      http.post("*/brokers/groww/sync", () => HttpResponse.json({
        import_batch_id: "b1", imported: 2, duplicates: 1, rejected_total: 1, ignored: 0, notes: [],
        rejected: [{ row: 3, code: "isin_unresolved", message: "NEWCO has no ISIN from the broker and none in your earlier trades; upload that tradebook once to link it" }],
        text: "2 new trades added, 1 already in your ledger, 1 trade not stored (see why below).",
      })),
    );
    renderApp("/upload");
    await userEvent.click(await screen.findByRole("button", { name: /Connect a broker instead/ }));
    const dialog = await screen.findByRole("dialog", { name: "Connect a broker" });
    await userEvent.selectOptions(await within(dialog).findByLabelText("Broker"), "groww");
    await userEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Continue" })); // a token broker has nothing to enter in step 2
    const token = within(dialog).getByLabelText("Access token");
    expect(token).toHaveAttribute("type", "password");
    await userEvent.type(token, "pasted");
    await userEvent.click(within(dialog).getByRole("button", { name: "Authorise" }));
    expect(await within(dialog).findByText(/Groww is authorised/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Sync now" }));
    expect(await within(dialog).findByText("2 new trades added, 1 already in your ledger, 1 trade not stored (see why below).")).toBeInTheDocument();
    await userEvent.click(within(dialog).getByText(/Why this trade was not stored/));
    expect(within(dialog).getByText(/NEWCO has no ISIN/)).toBeInTheDocument();
  });

  it("the dialog closes with Escape and returns focus to the button that opened it", async () => {
    serve("valued");
    brokers([ZERODHA]);
    renderApp("/upload");
    const open = await screen.findByRole("button", { name: /Connect a broker instead/ });
    await userEvent.click(open);
    await screen.findByRole("dialog", { name: "Connect a broker" });
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Connect a broker" })).toBeNull();
    expect(open).toHaveFocus();
  });
});

describe("brokers on the Sources screen", () => {
  it("lists each broker with its limit and one action for its state, and says what happened after a login", async () => {
    serve("valued");
    brokers([ZERODHA, { ...GROWW, connected: true, connected_text: "Authorised 4 Dec 2026, 14:05 IST", last_sync_text: "Last sync 4 Dec 2026, 14:06 IST: 2 new trades added, 0 already in your ledger." }]);
    renderApp("/sources?broker=zerodha&result=state_mismatch");
    const panel = await screen.findByRole("region", { name: /Connect a broker/ });
    expect(within(panel).getByRole("status")).toHaveTextContent(/did not start from this app/);
    const rows = within(panel).getAllByRole("listitem");
    expect(within(rows[0]!).getByText("Not connected")).toBeInTheDocument();
    expect(within(rows[0]!).getByRole("button", { name: "Connect" })).toBeInTheDocument();
    expect(within(rows[1]!).getByText("Authorised")).toBeInTheDocument();
    expect(within(rows[1]!).getByText(/Last sync 4 Dec 2026/)).toBeInTheDocument();
    expect(within(rows[1]!).getByRole("button", { name: "Sync now" })).toBeInTheDocument();
    expect(within(rows[1]!).getByRole("button", { name: "Disconnect" })).toBeInTheDocument();
  });

  it("shows nothing when the server offers no brokers", async () => {
    serve("valued");
    renderApp("/sources");
    await screen.findByRole("heading", { name: /Sources/ });
    expect(screen.queryByRole("region", { name: /Connect a broker/ })).toBeNull();
  });
});
