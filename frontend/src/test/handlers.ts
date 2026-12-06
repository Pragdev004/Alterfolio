import { http, HttpResponse } from "msw";

import { recordedAsk, recordedCard, recordedErrors, recordedImports, recordedOverview, scenarios, type ScenarioName } from "./fixtures";
import { noRejections, server } from "./server";

export interface Seen {
  asOf: (string | null)[];
}

/** Serve one recorded scenario. `as_of` values are captured so a test can see what the UI asked for. */
export function serve(name: ScenarioName, seen: Seen = { asOf: [] }): Seen {
  const s = scenarios[name];
  const capture = (request: Request) => {
    seen.asOf.push(new URL(request.url).searchParams.get("as_of"));
  };
  server.use(
    http.get("*/api/analysis/meta", () => HttpResponse.json(s.meta)),
    http.get("*/api/analysis/trips", ({ request }) => {
      capture(request);
      return HttpResponse.json(s.trips);
    }),
    http.get("*/api/analysis/trips/:id", ({ request, params }) => {
      capture(request);
      if (s.trip && params.id === s.trip.trip.trip_id) return HttpResponse.json(s.trip);
      return HttpResponse.json(recordedErrors.trip_not_found.body, { status: recordedErrors.trip_not_found.status });
    }),
    http.get("*/api/analysis/regimes", () => HttpResponse.json(s.regimes)),
    http.get("*/trades", () => HttpResponse.json(s.trades)),
    http.get("*/api/analysis/biases", ({ request }) => {
      capture(request);
      return HttpResponse.json(s.biases);
    }),
    http.get("*/portfolio/summary", () => HttpResponse.json(s.summary ?? scenarios.empty.summary!)),
    http.get("*/portfolio/holdings", () => HttpResponse.json(s.holdings ?? [])),
    http.get("*/imports/status", () => HttpResponse.json(s.status ?? noRejections)),
    http.get("*/overview", () => HttpResponse.json(name === "valued" ? recordedOverview.valued : recordedOverview.empty)),
    http.get("*/api/fundamentals/audit", () => HttpResponse.json({ as_of: "2026-11-30", as_of_display: "30 Nov 2026", disclaimer: "These are review triggers computed from reported statements: conventions, not a verdict on the business, a valuation or a forecast.", benchmark_text: "No verified 10-year G-Sec yield is configured, so the earnings-yield check is unavailable.", holdings: [], empty_text: "You hold nothing on this day, so there is nothing to check." })),
    http.get("*/sources", () => HttpResponse.json([])),
    http.get("*/brokers", () => HttpResponse.json([])), // Feature 033: no brokers unless a test serves some
    http.get("*/sources/cas", () => HttpResponse.json({ snapshot: null, empty_text: "No CAS statement imported yet. Upload one from CAMS, KFintech, NSDL or CDSL." })),
    http.get("*/audit/card", () => HttpResponse.json(recordedCard)),
  );
  return seen;
}

export const failWith = {
  network: () => HttpResponse.error(),
  server: () => HttpResponse.json({ detail: "boom" }, { status: 500 }),
  notSealed: () => HttpResponse.json(recordedErrors.not_sealed.body, { status: recordedErrors.not_sealed.status }),
};

type Recorded = { status: number; body: Record<string, unknown> };
const reply = (r: Recorded) => HttpResponse.json(r.body, { status: r.status });

/** Answer the next POSTs with a recorded response. */
export const serveImport = (key: keyof typeof recordedImports) => server.use(http.post("*/imports/tradebook", () => reply(recordedImports[key]!)));
export const serveAsk = (key: keyof typeof recordedAsk) => server.use(http.post("*/api/analyst/ask", () => reply(recordedAsk[key]!)));
