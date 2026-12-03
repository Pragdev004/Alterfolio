import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

const PASSWORD = "SENTINEL-pw-ABCDE1234F";
const snapshot = {
  id: "s1", source_label: "NSDL/CDSL demat", period_display: "1 Apr 2026 to 30 Nov 2026", pan_masked: "XXXXX1234E", recorded_at: "2026-12-03T10:00:00Z",
  freshness_text: "As entered / CAS snapshot, imported 3 Dec 2026, 3:30 pm.", warning_count: 0, not_in_ledger_value: "700", not_in_ledger_display: "₹700", overlap_count: 1,
  total_note: "As entered / CAS snapshot: values are as printed on the statement and are not included in your total assets.",
  holdings: [
    { isin: "INE002A01018", name: "Reliance", kind: "EQUITY", quantity: "10", quantity_display: "10", price: "100", price_display: "₹100", value: "1000", value_display: "₹1,000", in_ledger: true, overlap_text: "Also in your ledger: counted there, not here." },
    { isin: "INE999Z01010", name: "Other", kind: "EQUITY", quantity: "7", quantity_display: "7", price: null, price_display: "Not stated", value: "700", value_display: "₹700", in_ledger: false, overlap_text: "Only on this statement." },
  ],
};

async function pick() {
  serve("valued");
  server.use(http.get("*/sources", () => HttpResponse.json([])));
  renderApp("/sources");
  const input = await screen.findByLabelText("Statement (PDF)");
  await userEvent.upload(input, new File(["%PDF-1.4"], "cas.pdf", { type: "application/pdf" }));
}

describe("CAS import on Sources", () => {
  it("shows an honest empty state first", async () => {
    serve("valued");
    renderApp("/sources");
    expect(await screen.findByText(/No CAS statement imported yet/)).toBeInTheDocument();
  });

  it("sends the file and password as one form, clears the password field, and never shows it again", async () => {
    let seen = "";
    // Raw multipart text: jsdom's File and undici's File do not interoperate, so request.formData() cannot be used here.
    server.use(http.post("*/sources/cas", async ({ request }) => {
      seen = await request.text();
      return HttpResponse.json({ snapshot, empty_text: "" }, { status: 201 });
    }));
    await pick();
    await userEvent.type(screen.getByLabelText("Password"), PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Import statement" }));
    const latest = await screen.findByLabelText("Latest CAS statement");
    expect(seen).toContain('name="password"');
    expect(seen).toContain(PASSWORD);
    expect(seen).toContain('name="file"');
    expect(screen.getByLabelText("Password")).toHaveValue("");
    expect(document.body.textContent).not.toContain(PASSWORD);
    expect(latest).toHaveTextContent("PAN XXXXX1234E");
    expect(latest).toHaveTextContent("As entered / CAS snapshot");
  });

  it("marks holdings the ledger already holds and totals only the rest", async () => {
    server.use(http.post("*/sources/cas", () => HttpResponse.json({ snapshot, empty_text: "" }, { status: 201 })));
    await pick();
    await userEvent.type(screen.getByLabelText("Password"), PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Import statement" }));
    const latest = await screen.findByLabelText("Latest CAS statement");
    const rows = within(latest).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("In ledger");
    expect(rows[2]).toHaveTextContent("Statement only");
    expect(latest).toHaveTextContent("Not in your ledger: ₹700");
  });

  it("shows the server's reason for a wrong password without echoing it", async () => {
    server.use(http.post("*/sources/cas", () => HttpResponse.json({ detail: { code: "cas_wrong_password", message: "the statement could not be unlocked with that password" } }, { status: 422 })));
    await pick();
    await userEvent.type(screen.getByLabelText("Password"), PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Import statement" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("could not be unlocked");
    await waitFor(() => expect(screen.getByLabelText("Password")).toHaveValue(""));
    expect(document.body.textContent).not.toContain(PASSWORD);
  });
});
