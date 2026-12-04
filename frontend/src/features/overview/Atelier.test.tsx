import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { recordedStatusGaps } from "../../test/fixtures";
import { serve } from "../../test/handlers";
import { renderApp } from "../../test/render";
import { server } from "../../test/server";

describe("set-up path and trust line", () => {
  it("counts trades, gap-free history and a statement from API state, and says when the ledger is complete", async () => {
    serve("valued");
    server.use(
      http.get("*/imports/status", () => HttpResponse.json({ ...recordedStatusGaps, gaps: [], gap_text: null, rejected_rows_total: 0 })),
      http.get("*/sources/cas", () => HttpResponse.json({ empty_text: "", snapshot: { id: "1", source_label: "CDSL", period_display: "p", pan_masked: "XXXXX1234E", freshness_text: "f", total_note: "t", warning_count: 0, overlap_count: 0, not_in_ledger_display: "₹0.00", not_in_ledger_value: "0", recorded_at: "2026-12-01T00:00:00Z", holdings: [] } })),
    );
    renderApp("/overview");
    const tile = (await screen.findByRole("heading", { name: "Set-up" })).closest("section")!;
    const list = await within(tile).findByRole("list", { name: "3 of 3 set up" });
    expect(list.querySelectorAll(".done")).toHaveLength(3);
  });

  it("Overview states the promise in words", async () => {
    serve("valued");
    renderApp("/overview");
    expect(await screen.findByText("Educational, not advice. Numbers come only from your ledger.")).toBeInTheDocument();
  });
});
