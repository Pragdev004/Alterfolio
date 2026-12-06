import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, postFile, postForm, postJson, sendJson } from "./client";
import { ApiError } from "./errors";
import type { BrokerAuthoriseOut, BrokerOut, BrokerSyncOut, TradeInBody, AskOut, CasLatestOut, ChargesOut, ChecklistAuditOut, BreakdownIn, BreakdownOut, CopilotAnswerOut, CopilotAskIn, PackOut, PackVerifyOut, PreviewOut, ProvidersOut, BalanceOut, BiasesOut, CardOut, HoldingOut, ImportResult, ImportStatus, MetaOut, OverviewOut, RegimesOut, SourceOut, SourceProfile, SummaryOut, TradeOut, TripDetailOut, TripsOut } from "./types";

// The backend caches per ledger version and a sealed day never changes, so results stay fresh for a long time.
const STALE = 30 * 60 * 1000;

/** Default for the QueryClient: a 4xx is final, anything else gets one more try. */
export const retryOnce = (count: number, error: unknown) => !(error instanceof ApiError && error.kind === "client") && count < 1;

export const useMeta = () =>
  useQuery({ queryKey: ["analysis", "meta"], queryFn: ({ signal }) => getJson<MetaOut>("/api/analysis/meta", {}, signal), staleTime: STALE });

/** `asOf` null = the server's latest sealed day. One query key per (endpoint, as_of). */
export const useTrips = (asOf: string | null) =>
  useQuery({
    queryKey: ["analysis", "trips", asOf],
    queryFn: ({ signal }) => getJson<TripsOut>("/api/analysis/trips", { as_of: asOf }, signal),
    staleTime: STALE,
  });

export const useTripDetail = (tripId: string, asOf: string | null) =>
  useQuery({
    queryKey: ["analysis", "trip", tripId, asOf],
    queryFn: ({ signal }) => getJson<TripDetailOut>(`/api/analysis/trips/${encodeURIComponent(tripId)}`, { as_of: asOf }, signal),
    staleTime: STALE,
  });

/** Used only to tell "no trades yet" from "no closed trips yet" on an empty trip list. */
export const useTrades = (enabled: boolean) =>
  useQuery({ queryKey: ["trades"], queryFn: ({ signal }) => getJson<TradeOut[]>("/trades", {}, signal), enabled, staleTime: STALE });

export const useRegimes = (asOf: string | null) =>
  useQuery({
    queryKey: ["analysis", "regimes", asOf],
    queryFn: ({ signal }) => getJson<RegimesOut>("/api/analysis/regimes", { as_of: asOf }, signal),
    staleTime: STALE,
  });

export const useBiases = (asOf: string | null) =>
  useQuery({
    queryKey: ["analysis", "biases", asOf],
    queryFn: ({ signal }) => getJson<BiasesOut>("/api/analysis/biases", { as_of: asOf }, signal),
    staleTime: STALE,
  });

// Holdings are current, not as-of, and prices move: keep them fresh for a minute only.
/** Paced by the server: it says how long to wait (a steady minute while the market is open, calm when closed). No per-second ticks,
 * no clock logic here, and nothing is polled while the tab is hidden. */
export const useSummary = () =>
  useQuery({
    queryKey: ["portfolio", "summary"],
    queryFn: ({ signal }) => getJson<SummaryOut>("/portfolio/summary", {}, signal),
    staleTime: 60_000,
    refetchInterval: (query) => (query.state.data ? query.state.data.pacing.refresh_after_seconds * 1000 : false),
    refetchIntervalInBackground: false,
  });

export const useHoldings = () =>
  useQuery({ queryKey: ["portfolio", "holdings"], queryFn: ({ signal }) => getJson<HoldingOut[]>("/portfolio/holdings", {}, signal), staleTime: 60_000 });

/** Past uploads and how many rows were rejected: Holdings and Trips warn from this. */
export const useImportStatus = () =>
  useQuery({ queryKey: ["imports", "status"], queryFn: ({ signal }) => getJson<ImportStatus>("/imports/status", {}, signal), staleTime: 60_000 });

/** An import changes the ledger, so everything derived from it is refetched. */
export function useImportTradebook() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => postFile<ImportResult>("/imports/tradebook", file),
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: ["analysis"] }), client.invalidateQueries({ queryKey: ["portfolio"] }), client.invalidateQueries({ queryKey: ["trades"] }), client.invalidateQueries({ queryKey: ["imports"] })]),
  });
}

/** Feature 033: connect a broker instead of uploading a file. Keys, secrets and tokens are sent once and never read back. */
export const useBrokers = () =>
  useQuery({ queryKey: ["brokers"], queryFn: ({ signal }) => getJson<BrokerOut[]>("/brokers", {}, signal), staleTime: 15_000,
    // a daily login can lapse while the app stays open; with a broker authorised the server syncs each minute, so look as often
    refetchInterval: (query) => (query.state.data?.some((b) => b.connected) ? 60_000 : 5 * 60_000), refetchIntervalInBackground: false });

const refreshBrokers = (client: ReturnType<typeof useQueryClient>) => client.invalidateQueries({ queryKey: ["brokers"] });

export interface OwnAppArgs { code: string; api_key: string; api_secret: string }

export function useConnectBroker() {
  const client = useQueryClient();
  return useMutation({
    // A code alone: the server uses the app this login already holds, else its own (nothing typed). With a key and secret: the user's own app, kept in server memory only.
    mutationFn: (arg: string | OwnAppArgs) => typeof arg === "string"
      ? postJson<BrokerAuthoriseOut>(`/brokers/${encodeURIComponent(arg)}/connect`, {})
      : postJson<BrokerAuthoriseOut>(`/brokers/${encodeURIComponent(arg.code)}/connect`, { api_key: arg.api_key, api_secret: arg.api_secret }),
    onSettled: () => refreshBrokers(client),
  });
}

export function usePasteBrokerToken() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ code, access_token }: { code: string; access_token: string }) => postJson<BrokerOut>(`/brokers/${encodeURIComponent(code)}/token`, { access_token }),
    onSettled: () => refreshBrokers(client),
  });
}

/** A sync is an import: the ledger changes, so everything derived from it is refetched. */
export function useSyncBroker() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (code: string) => postJson<BrokerSyncOut>(`/brokers/${encodeURIComponent(code)}/sync`, {}),
    onSettled: () => Promise.all(["brokers", "analysis", "portfolio", "trades", "imports", "overview", "sources"].map((k) => client.invalidateQueries({ queryKey: [k] }))),
  });
}

export function useDisconnectBroker() {
  const client = useQueryClient();
  return useMutation({ mutationFn: (code: string) => sendJson<void>("DELETE", `/brokers/${encodeURIComponent(code)}`), onSettled: () => refreshBrokers(client) });
}

export const ASK_TIMEOUT_MS = 60_000;

/** The calm Overview: assets, liabilities, net worth, P&L and trading cashflow, every figure a server string. */
export const useOverview = () =>
  useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => getJson<OverviewOut>("/overview", {}, signal),
    staleTime: 60_000,
    refetchInterval: (query) => { const s = query.state.data?.refresh_after_seconds; return s ? s * 1000 : false; }, // same server pacing as Holdings
    refetchIntervalInBackground: false,
  });

/** Registered profiles and their sources (masked PAN only: the server never returns a full PAN). */
export const useSources = () =>
  useQuery({ queryKey: ["sources"], queryFn: ({ signal }) => getJson<SourceProfile[]>("/sources", {}, signal), staleTime: 60_000 });

const refreshHub = (client: ReturnType<typeof useQueryClient>) =>
  Promise.all([client.invalidateQueries({ queryKey: ["sources"] }), client.invalidateQueries({ queryKey: ["overview"] })]);

export function useCreateProfile() {
  const client = useQueryClient();
  return useMutation({ mutationFn: (body: { label: string; pan: string | null }) => postJson<SourceProfile>("/sources/profiles", body), onSuccess: () => refreshHub(client) });
}

export function useCreateSource() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { profile_id: string; kind: string; name: string; broker_code: string | null }) => postJson<SourceOut>("/sources", body),
    onSuccess: () => refreshHub(client),
  });
}

export function useAddBalance() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ sourceId, ...body }: { sourceId: string; as_of: string; amount: string }) => postJson<BalanceOut>(`/sources/${sourceId}/balances`, body),
    onSuccess: () => refreshHub(client),
  });
}

/** Fetched only when the user asks for the card; nothing is uploaded anywhere. */
export const fetchAuditCard = (): Promise<CardOut> => getJson<CardOut>("/audit/card");

export const useAsk = () =>
  useMutation({ mutationFn: (body: { question: string; as_of: string }) => postJson<AskOut>("/api/analyst/ask", body, AbortSignal.timeout(ASK_TIMEOUT_MS)) });


// ---- Copilot (Feature 019). Keys go to the server once and are never kept here; nothing below stores a key. ----

export const useProviders = () =>
  useQuery({ queryKey: ["ai", "providers"], queryFn: ({ signal }) => getJson<ProvidersOut>("/api/ai/providers", {}, signal), staleTime: 5_000 });

/** Every picker change returns the fresh provider list, so the cache is replaced rather than refetched. */
function useProvidersMutation<V>(run: (v: V) => Promise<ProvidersOut>) {
  const client = useQueryClient();
  return useMutation({ mutationFn: run, onSuccess: (data) => client.setQueryData(["ai", "providers"], data) });
}
export const useSelectModel = () => useProvidersMutation((v: { provider: string; model: string }) => sendJson<ProvidersOut>("PUT", "/api/ai/selection", v));
export const useClearSelection = () => useProvidersMutation(() => sendJson<ProvidersOut>("DELETE", "/api/ai/selection"));
export const useSaveKey = () => useProvidersMutation((v: { provider: string; key: string }) => sendJson<ProvidersOut>("PUT", `/api/ai/keys/${encodeURIComponent(v.provider)}`, { key: v.key }));
export const useForgetKey = () => useProvidersMutation((provider: string) => sendJson<ProvidersOut>("DELETE", `/api/ai/keys/${encodeURIComponent(provider)}`));
export const useConsent = () => useProvidersMutation((v: { provider: string; agreed: boolean }) => postJson<ProvidersOut>("/api/ai/consent", v));

export const useCopilotPreview = () => useMutation({ mutationFn: (b: CopilotAskIn) => postJson<PreviewOut>("/api/copilot/preview", b) });
export const useCopilotAsk = () => useMutation({ mutationFn: (b: CopilotAskIn) => postJson<CopilotAnswerOut>("/api/copilot/ask", b) });
export const useMakePack = () => useMutation({ mutationFn: (b: CopilotAskIn) => postJson<PackOut>("/api/copilot/pack", b) });
export const useVerifyPack = () => useMutation({ mutationFn: (b: { pack_id: string; answer_text: string }) => postJson<PackVerifyOut>("/api/copilot/pack/verify", b) });
export const useBreakdown = () => useMutation({ mutationFn: (b: BreakdownIn) => postJson<BreakdownOut>("/api/copilot/breakdown", b) });


// ---- CAS statement import (Feature 020). The password goes to the server once; it is never stored or kept in query state. ----

export const useCas = () => useQuery({ queryKey: ["sources", "cas"], queryFn: ({ signal }) => getJson<CasLatestOut>("/sources/cas", {}, signal), staleTime: 60_000 });

export function useImportCas() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (v: { file: File; password: string }) => postForm<CasLatestOut>("/sources/cas", v.file, { password: v.password }),
    onSuccess: (data) => { client.setQueryData(["sources", "cas"], data); void client.invalidateQueries({ queryKey: ["overview"] }); },
  });
}


// ---- Business and cash quality checklist (Feature 021): review triggers from reported statements, formatted by the server. ----

export const useFundamentalsAudit = () =>
  useQuery({ queryKey: ["fundamentals", "audit"], queryFn: ({ signal }) => getJson<ChecklistAuditOut>("/api/fundamentals/audit", {}, signal), staleTime: 60_000 });

/** Estimated statutory charges on the ledger, with the rates' verification label (Feature 017). Server strings only. */
export const useCharges = () =>
  useQuery({ queryKey: ["portfolio", "charges"], queryFn: ({ signal }) => getJson<ChargesOut>("/portfolio/charges", {}, signal), staleTime: 60_000 });

/** Log one trade through the existing ledger endpoint (same validation as any manual trade). A new trade changes everything derived from
 * the ledger, so each of those queries is refetched and the screens update without a reload. */
export function useLogTrade() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: TradeInBody) => postJson<TradeOut>("/trades", body),
    onSuccess: () => Promise.all(["overview", "portfolio", "analysis", "fundamentals", "trades", "imports", "sources"].map((k) => client.invalidateQueries({ queryKey: [k] }))),
  });
}
