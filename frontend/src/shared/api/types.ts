import type { components } from "./schema";

type S = components["schemas"];

export type NumberOut = S["NumberOut"];
export type DateOut = S["DateOut"];
export type MetaOut = S["MetaOut"];
export type TripsOut = S["TripsOut"];
export type TripRow = S["TripRowOut"];
export type TripDetailOut = S["TripDetailOut"];
export type TripDetailRow = S["TripDetailRowOut"];
export type Outcome = S["OutcomeOut"];
export type Histogram = S["HistogramOut"];
export type RegimeTag = S["RegimeTagOut"];
export type BaselineSummary = S["BaselineSummaryOut"];
export type RegimesOut = S["RegimesOut"];
export type TradeOut = S["TradeOut"];
export type SummaryOut = S["SummaryOut"];
export type SummaryHolding = S["SummaryHoldingOut"];
export type HoldingOut = S["HoldingOut"];
export type ImportResult = S["ImportResultOut"];
export type ImportStatus = S["ImportStatusOut"];
export type ImportBatch = S["ImportBatchOut"];
export type BiasesOut = S["BiasesOut"];
export type BiasOut = S["BiasOut"];
export type OverviewOut = S["OverviewOut"] & { refresh_after_seconds?: number }; // schema.d.ts is stale; the server paces polling
export type CardOut = S["CardOut"];
export type CardLine = S["CardLineOut"];
export type SourceProfile = S["SourceProfileOut"];
export type SourceOut = S["SourceOut"];
export type BalanceOut = S["BalanceOut"];

/** Feature 033 broker connect. Hand-written until `npm run gen:openapi && npm run gen:types` is run (schema.d.ts is stale); the server owns every string. */
export interface BrokerOut {
  code: string;
  name: string;
  auth: "redirect" | "paste";
  fields: string[];
  history_days: number;
  limit_text: string;
  setup_text: string;
  setup_url: string | null;
  redirect_uri: string;
  configured: boolean;
  connected: boolean;
  connected_text: string | null;
  last_sync_text: string | null;
  own_app_guide: BrokerGuideStep[];
  history_url: string | null;
  history_text: string | null;
  needs_reconnect: boolean;
  reconnect_text: string | null;
}
export interface BrokerGuideStep { title: string; body: string; url: string | null; copies: { label: string; value: string }[] }
export interface BrokerAuthoriseOut { kind: "redirect" | "paste"; url: string | null }
export interface BrokerSyncOut {
  import_batch_id: string;
  imported: number;
  duplicates: number;
  rejected_total: number;
  rejected: { row: number; code: string; message: string }[];
  ignored: number;
  text: string;
  notes: string[];
}

/** `POST /api/analyst/ask` has no response model in OpenAPI; this is its documented body (spec 013 section 3). */
export interface AskOut {
  text: string;
  citations: { kind: string; ref: string }[];
  verified: boolean;
  as_of: string;
  attempts: number;
  answer_source: "template" | "llm";
}

export type ProvidersOut = S["ProvidersOut"];
export type ProviderOut = S["ProviderOut"];
export type PreviewOut = S["PreviewOut"];
export type CopilotAnswerOut = S["CopilotAnswerOut"];
export type PackOut = S["PackOut"];
export type PackVerifyOut = S["PackVerifyOut"];
export type BreakdownOut = S["BreakdownOut"];
export type CopilotTool = "auto" | "digital_auditor" | "fundamental_researcher";
export interface CopilotAskIn { question: string; as_of: string; tool: CopilotTool; holding_isin?: string }
export interface BreakdownIn { kind: "holding" | "date_range" | "batch" | "cashflow"; isin?: string; from_date?: string; to_date?: string; batch_id?: string; as_of?: string }
export type CasLatestOut = S["CasLatestOut"];
export type CasSnapshotOut = S["CasSnapshotOut"];
export type ChecklistAuditOut = S["ChecklistAuditOut"];
export type ChecklistHoldingOut = S["ChecklistHoldingOut"];
export type ChargesOut = S["ChargesOut"];
export type ChargeTotals = S["ChargeTotalsOut"];

/** The body of `POST /trades` (a new manual trade). Decimals travel as strings, never numbers. */
export type TradeInBody = S["TradeIn"];
