import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import type { BrokerOut } from "../../shared/api/types";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const GUIDE = [
  { title: "Open Kite Connect and sign in", body: "Sign up with any email if you have no developer account.", url: "https://developers.kite.trade/", copies: [] },
  { title: "Create a Personal app", body: "Choose the free Personal type and use these values.", url: "https://developers.kite.trade/create",
    copies: [{ label: "App name", value: "Alterfolio" }, { label: "Redirect URL", value: "http://127.0.0.1:8000/brokers/zerodha/callback" }] },
  { title: "Copy the API key and secret", body: "Open your new app. Alterfolio keeps them in memory only.", url: null, copies: [] },
  { title: "Log in at Zerodha", body: "If it says 'The user is not enabled for the app', the Client ID on your app is not the account you logged in with.", url: null, copies: [] },
];
const ZERODHA: BrokerOut = {
  code: "zerodha", name: "Zerodha (Kite Connect)", auth: "redirect", fields: ["api_key", "api_secret"], history_days: 0,
  limit_text: "Kite Connect returns only today's trades.", setup_text: "Create an app.", setup_url: null, redirect_uri: "http://127.0.0.1:8000/brokers/zerodha/callback",
  configured: false, connected: false, connected_text: null, last_sync_text: null, own_app_guide: GUIDE, history_url: null, history_text: null,
  needs_reconnect: false, reconnect_text: null,
};
const brokers = (list: BrokerOut[]) => server.use(http.get("*/brokers", () => HttpResponse.json(list)));

async function openGuide(list: BrokerOut[] = [ZERODHA]) {
  serve("valued");
  brokers(list);
  renderApp("/sources");
  await userEvent.click(await screen.findByRole("button", { name: "Connect" }));
  return screen.findByRole("form", { name: /Set up your own/ });
}

describe("Own app guide", () => {
  it("opens straight on the guide when the server has no app of its own, starting at step 1", async () => {
    const form = await openGuide();
    const steps = within(form).getAllByRole("listitem");
    expect(steps).toHaveLength(4);
    expect(steps[0]).toHaveAttribute("data-state", "current");
    expect(within(form).getByText(GUIDE[0]!.body)).toBeInTheDocument();
    expect(within(form).getByRole("link", { name: "Open this page" })).toHaveAttribute("href", "https://developers.kite.trade/");
  });

  it("ticks a step when you say you did it and moves on, with the values to copy filled in by the server", async () => {
    const form = await openGuide();
    await userEvent.click(within(form).getByRole("button", { name: "I have done this" }));
    const steps = within(form).getAllByRole("listitem");
    expect(steps[0]).toHaveAttribute("data-state", "done");
    expect(steps[1]).toHaveAttribute("data-state", "current");
    expect(within(form).getByLabelText("Redirect URL")).toHaveValue(ZERODHA.redirect_uri);
    expect(within(form).getByLabelText("App name")).toHaveValue("Alterfolio");
  });

  it("will not authorise until the key and secret are filled, then sends the user's own app once and clears the secret", async () => {
    let body: unknown = "none";
    server.use(http.post("*/brokers/zerodha/connect", async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ kind: "redirect", url: "https://kite.example/login?state=s1" });
    }));
    const form = await openGuide();
    await userEvent.click(within(form).getByRole("button", { name: "I have done this" }));
    await userEvent.click(within(form).getByRole("button", { name: "I have done this" }));
    expect(within(form).getByLabelText("API secret")).toHaveAttribute("type", "password");
    await userEvent.type(within(form).getByLabelText("API key"), "MyOwnKey12345678");
    expect(within(form).getAllByRole("listitem")[2]).toHaveAttribute("data-state", "current"); // the secret is still missing
    await userEvent.type(within(form).getByLabelText("API secret"), "my-own-secret-value-abcdef");
    expect(within(form).getAllByRole("listitem")[2]).toHaveAttribute("data-state", "done");
    expect(within(form).getByLabelText("API secret")).toHaveValue("my-own-secret-value-abcdef"); // typing never closes the step under you
    await userEvent.click(within(form).getByRole("button", { name: "Next" }));
    await userEvent.click(await within(form).findByRole("button", { name: "Authorise on Zerodha" }));
    await waitFor(() => expect(body).toEqual({ api_key: "MyOwnKey12345678", api_secret: "my-own-secret-value-abcdef" }));
    expect(await screen.findByRole("link", { name: /Authorise on Zerodha/ })).toHaveAttribute("href", "https://kite.example/login?state=s1");
    expect(screen.getByText(/not enabled for the app/)).toBeInTheDocument(); // the fix for the error people hit is on the page they land on
  });

  it("keeps the authorise button disabled while a field is empty", async () => {
    const form = await openGuide();
    await userEvent.click(within(form).getByRole("button", { name: /Log in at Zerodha/ }));
    expect(within(form).getByRole("button", { name: "Authorise on Zerodha" })).toBeDisabled();
  });

  it("says why when the server refuses the app and keeps the guide open", async () => {
    server.use(http.post("*/brokers/zerodha/connect", () => HttpResponse.json({ detail: { code: "bad_credentials", message: "The broker did not accept these details." } }, { status: 400 })));
    const form = await openGuide();
    await userEvent.click(within(form).getByRole("button", { name: /Copy the API key and secret/ }));
    await userEvent.type(within(form).getByLabelText("API key"), "MyOwnKey12345678");
    await userEvent.type(within(form).getByLabelText("API secret"), "my-own-secret-value-abcdef");
    await userEvent.click(within(form).getByRole("button", { name: /Log in at Zerodha/ }));
    await userEvent.click(within(form).getByRole("button", { name: "Authorise on Zerodha" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent("did not accept");
    expect(screen.getByRole("form", { name: /Set up your own/ })).toBeInTheDocument();
  });

  it("with a server app, one click is still the default and the guide is one link away", async () => {
    serve("valued");
    brokers([{ ...ZERODHA, configured: true }]);
    renderApp("/sources");
    await userEvent.click(await screen.findByRole("button", { name: "Connect" }));
    expect(await screen.findByText(/You type no key and no secret/)).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: /Set up your own/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Use your own app/ }));
    expect(await screen.findByRole("form", { name: /Set up your own/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Use the one-click login instead" }));
    expect(await screen.findByText(/You type no key and no secret/)).toBeInTheDocument();
  });
});
