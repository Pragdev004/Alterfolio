import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedTrade } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const fill = async (dlg: HTMLElement, v: { symbol?: string; isin?: string; qty?: string; price?: string; date?: string; fee?: string }) => {
  const type = async (label: string, text?: string) => { if (text !== undefined) await userEvent.type(within(dlg).getByLabelText(label), text); };
  await type("Symbol", v.symbol);
  await type("ISIN", v.isin);
  await type("Quantity", v.qty);
  await type("Price per unit (₹)", v.price);
  await type("Brokerage (₹, optional)", v.fee);
  if (v.date) fireEvent.change(within(dlg).getByLabelText("Trade date"), { target: { value: v.date } }); // jsdom cannot type into a date input
};

const openDialog = async () => {
  const view = renderApp("/overview");
  const [button] = await screen.findAllByRole("button", { name: "Log trade" });
  await userEvent.click(button!);
  return { ...view, dlg: await screen.findByRole("dialog", { name: "Log a trade" }) };
};

describe("Log trade", () => {
  it("is offered in the sidebar, the header and on Overview and Holdings & Habits, and opens the same dialog", async () => {
    serve("valued");
    const { router } = renderApp("/overview");
    expect((await screen.findAllByRole("button", { name: "Log trade" })).length).toBe(3); // sidebar, header (phones) and page
    await act(() => router.navigate("/holdings"));
    await screen.findByRole("heading", { level: 1, name: "Holdings" });
    expect(screen.getAllByRole("button", { name: "Log trade" }).length).toBe(3);
    await userEvent.click(screen.getAllByRole("button", { name: "Log trade" })[2]!); // the page-level button
    expect(await screen.findByRole("dialog", { name: "Log a trade" })).toBeInTheDocument();
  });

  it("explains empty or malformed fields in words and sends nothing", async () => {
    serve("valued");
    let posted = 0;
    server.use(http.post("*/trades", () => { posted += 1; return HttpResponse.json(recordedTrade, { status: 201 }); }));
    const { dlg } = await openDialog();
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    expect(within(dlg).getByText("Enter the symbol.")).toBeInTheDocument();
    expect(within(dlg).getByText(/An ISIN has 12 characters/)).toBeInTheDocument();
    expect(within(dlg).getByText(/Enter a quantity above zero/)).toBeInTheDocument();
    expect(within(dlg).getByText("Pick the trade date.")).toBeInTheDocument();
    await fill(dlg, { symbol: "ab", isin: "INE000T01011", qty: "1e3", price: "10", date: "2026-11-20" });
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    expect(within(dlg).getByText(/Enter a quantity above zero, digits and a dot only/)).toBeInTheDocument();
    expect(posted).toBe(0);
  });

  it("posts exactly what was typed, as strings, then refreshes Overview, Holdings and the Audit", async () => {
    serve("valued");
    let body: Record<string, unknown> = {};
    server.use(http.post("*/trades", async ({ request }) => { body = (await request.json()) as Record<string, unknown>; return HttpResponse.json(recordedTrade, { status: 201 }); }));
    const { dlg, client } = await openDialog();
    await fill(dlg, { symbol: "democo", isin: "ine000t01011", qty: "2", price: "125.50", date: "2026-11-20" });
    // count refetches after the trade is recorded
    const origInvalidate = client.invalidateQueries.bind(client);
    const keys: string[] = [];
    client.invalidateQueries = ((f: { queryKey?: readonly unknown[] }) => { keys.push(String(f?.queryKey?.[0])); return origInvalidate(f as never); }) as typeof client.invalidateQueries;
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    expect(await within(dlg).findByText("Trade recorded")).toBeInTheDocument();
    expect(body).toEqual({
      symbol: "DEMOCO", isin: "INE000T01011", name: "DEMOCO", asset_type: "STOCK", exchange: "NSE", side: "BUY", quantity: "2", price_per_unit: "125.50",
      trade_timestamp: "2026-11-20T04:00:00Z", market_session: "REGULAR", currency: "INR", status: "EXECUTED", brokerage_fee: "0", taxes: "0",
    });
    expect(typeof body.quantity).toBe("string");
    expect(within(dlg).getByText(/BUY 2 DEMOCO at ₹125.50/)).toBeInTheDocument();
    expect(keys).toEqual(expect.arrayContaining(["overview", "portfolio", "analysis", "fundamentals"]));
  });

  it("a sale above what was held is refused by the ledger and the reason is shown, with the form kept", async () => {
    serve("valued");
    server.use(http.post("*/trades", () => HttpResponse.json({ detail: { code: "oversell", message: "Sell of 5 exceeds holdings of 2 on 2026-11-20." } }, { status: 422 })));
    const { dlg } = await openDialog();
    await userEvent.click(within(dlg).getByRole("radio", { name: "Sold" }));
    await fill(dlg, { symbol: "DEMOCO", isin: "INE000T01011", qty: "5", price: "130", date: "2026-11-20" });
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    expect(await within(dlg).findByText("That sell is more than you held at that time.")).toBeInTheDocument();
    expect(within(dlg).getByLabelText("Quantity")).toHaveValue("5");
  });

  it("typed fees go through as entered, and the dialog says charges are not estimated for typed trades", async () => {
    serve("valued");
    let body: Record<string, unknown> = {};
    server.use(http.post("*/trades", async ({ request }) => { body = (await request.json()) as Record<string, unknown>; return HttpResponse.json(recordedTrade, { status: 201 }); }));
    const { dlg } = await openDialog();
    expect(within(dlg).getByText(/estimated only for imported tradebooks that carried no fees/)).toBeInTheDocument();
    await fill(dlg, { symbol: "DEMOCO", isin: "INE000T01011", qty: "2", price: "125.50", date: "2026-11-20", fee: "20.5" });
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    await within(dlg).findByText("Trade recorded");
    expect(body.brokerage_fee).toBe("20.5");
  });

  it("Escape closes the dialog and a second trade can be logged straight after", async () => {
    serve("valued");
    server.use(http.post("*/trades", () => HttpResponse.json(recordedTrade, { status: 201 })));
    const { dlg } = await openDialog();
    await fill(dlg, { symbol: "DEMOCO", isin: "INE000T01011", qty: "2", price: "125.50", date: "2026-11-20" });
    await userEvent.click(within(dlg).getByRole("button", { name: "Record trade" }));
    await userEvent.click(await within(dlg).findByRole("button", { name: "Log another" }));
    expect(within(dlg).getByLabelText("Symbol")).toHaveValue("");
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Log a trade" })).toBeNull());
  });
});
