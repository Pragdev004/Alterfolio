import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedSources } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const RAW = "ABCPD1234E";
const useSources = (rows: object) => server.use(http.get("*/sources", () => HttpResponse.json(rows)));

describe("Sources and PAN vault", () => {
  it("lists profiles with the masked PAN and each source's derived status and dated basis", async () => {
    serve("valued");
    useSources(recordedSources);
    renderApp("/sources");
    const profile = recordedSources[0]!;
    const section = (await screen.findByRole("heading", { name: new RegExp(profile.label) })).closest("section")!;
    expect(section).toHaveTextContent(profile.pan_masked!);
    for (const s of profile.sources) {
      const row = within(section).getByRole("rowheader", { name: s.name }).closest("tr")!;
      expect(row).toHaveTextContent(s.basis_text);
      expect(row).toHaveTextContent(s.balance === null ? "Unavailable" : s.balance_display);
    }
    expect(document.body.textContent).not.toContain(RAW);
  });

  it("opens empty with a way to start, and links to the tradebook upload", async () => {
    serve("valued");
    renderApp("/sources");
    expect(await screen.findByText("No profile yet.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "uploaded tradebooks" })).toHaveAttribute("href", "/upload");
  });

  it("the PAN field is a password field, is cleared after saving, and the full PAN is never shown back", async () => {
    serve("valued");
    let sent: { label: string; pan: string | null } | undefined;
    server.use(http.post("*/sources/profiles", async ({ request }) => {
      sent = (await request.json()) as { label: string; pan: string | null };
      return HttpResponse.json({ id: "11111111-1111-1111-1111-111111111111", label: sent.label, pan_masked: "XXXXX1234E", sources: [] }, { status: 201 });
    }));
    renderApp("/sources");
    const pan = await screen.findByLabelText(/PAN \(optional\)/);
    expect(pan).toHaveAttribute("type", "password");
    expect(pan).toHaveAttribute("autocomplete", "off");
    await userEvent.type(screen.getByLabelText("Name"), "Me");
    await userEvent.type(pan, RAW);
    await userEvent.click(screen.getByRole("button", { name: "Add profile" }));
    await waitFor(() => expect(sent).toEqual({ label: "Me", pan: RAW }));
    await waitFor(() => expect(pan).toHaveValue(""));
    expect(document.body.textContent).not.toContain(RAW);
    expect(screen.getByText(/The full PAN is never stored, logged or shown again/)).toBeInTheDocument();
  });

  it("an invalid PAN shows the server's message without repeating what was typed", async () => {
    serve("valued");
    const typed = "NOTAPAN123";
    server.use(http.post("*/sources/profiles", () => HttpResponse.json(
      { detail: { code: "invalid_pan", message: "not a valid PAN (expected 10 characters: 5 letters, 4 digits, then 1 letter)" } }, { status: 422 })));
    renderApp("/sources");
    await userEvent.type(await screen.findByLabelText("Name"), "Me");
    await userEvent.type(screen.getByLabelText(/PAN \(optional\)/), typed);
    await userEvent.click(screen.getByRole("button", { name: "Add profile" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("not a valid PAN");
    expect(document.body.textContent).not.toContain(typed);
  });

  it("a balance is sent as a string with its date and shown as entered", async () => {
    serve("valued");
    useSources(recordedSources);
    let sent: Record<string, unknown> | undefined;
    server.use(http.post("*/sources/:id/balances", async ({ request }) => {
      sent = (await request.json()) as Record<string, unknown>;
      return HttpResponse.json({ id: "x", as_of: "2026-11-21", as_of_display: "21 Nov 2026", amount: "1.000000", amount_display: "₹1.00", recorded_at: "2026-11-21T10:00:00Z", recorded_at_display: "" }, { status: 201 });
    }));
    renderApp("/sources");
    const form = (await screen.findAllByRole("form", { name: /Enter a balance for Savings account/ }))[0]!;
    await userEvent.type(within(form).getByLabelText(/Date/), "2026-11-21");
    await userEvent.type(within(form).getByLabelText(/Amount/), "98765.40");
    await userEvent.click(within(form).getByRole("button", { name: "Save balance" }));
    await waitFor(() => expect(sent).toEqual({ as_of: "2026-11-21", amount: "98765.40" }));
    expect(typeof sent!.amount).toBe("string"); // never a float
  });

  it("a broker source with a code takes its status from uploads, so it offers no typed balance", async () => {
    serve("valued");
    const broker = recordedSources[0]!.sources.find((s) => s.kind === "BROKER")!;
    useSources([{ ...recordedSources[0]!, sources: [{ ...broker, broker_code: "ZERODHA" }] }]);
    renderApp("/sources");
    const row = (await screen.findByRole("rowheader", { name: broker.name })).closest("tr")!;
    expect(within(row).queryByRole("form")).toBeNull();
    expect(row).toHaveTextContent("Its value comes from your uploaded trades");
  });
});
