import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

/** Every screen that can warn about rejected rows asks for the import status; unless a test says otherwise, nothing was rejected. */
export const noRejections = { batches: [], rejected_rows_total: 0, warning: null };

/** The shell asks for the rates label and the G-Sec benchmark on every screen; unless a test says otherwise, neither is configured. */
export const noCharges = { status: "NOT_NEEDED", status_text: "Every trade carries its own charges, so net equals gross.", confidence: null, confidence_text: "No rates file is configured.", rates_verified_on: null, assumptions: [], holdings: [], realized: [], totals: null, trades_estimated: 0, trades_provided: 0, trades_without_rates: 0 };
export const noAudit = { as_of: "2026-11-30", as_of_display: "30 Nov 2026", disclaimer: "These are review triggers computed from reported statements: conventions, not a verdict on the business, a valuation or a forecast.", benchmark_text: "No verified 10-year G-Sec yield is configured, so the earnings-yield check is unavailable.", holdings: [], empty_text: "You hold nothing on this day, so there is nothing to check." };

export const server = setupServer(
  http.get("*/api/auth/me", () => HttpResponse.json({ signed_in: false, auth_required: false, account: null })), // Feature 034: signed out unless a test says otherwise
  http.get("*/imports/status", () => HttpResponse.json(noRejections)),
  http.get("*/brokers", () => HttpResponse.json([])), // Feature 033: the Upload screen lists brokers; none unless a test serves some
  http.get("*/portfolio/charges", () => HttpResponse.json(noCharges)),
  http.get("*/api/fundamentals/audit", () => HttpResponse.json(noAudit)),
);
