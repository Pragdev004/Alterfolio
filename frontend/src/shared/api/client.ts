import { ApiError } from "./errors";

type Params = Record<string, string | null | undefined>;

interface ErrorBody {
  detail?: { code?: string; message?: string; retry_after?: number } | { msg?: string }[] | string;
}

function detailOf(body: unknown): { code: string | null; message: string; retryAfter: number | null } {
  const detail = (body as ErrorBody | null)?.detail;
  if (detail && typeof detail === "object" && !Array.isArray(detail) && "code" in detail) {
    return { code: detail.code ?? null, message: detail.message ?? "", retryAfter: typeof detail.retry_after === "number" ? detail.retry_after : null };
  }
  if (typeof detail === "string") return { code: null, message: detail, retryAfter: null };
  if (Array.isArray(detail)) return { code: null, message: detail.map((d) => d.msg ?? "").join("; "), retryAfter: null };
  return { code: null, message: "", retryAfter: null };
}

async function send<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { ...init, headers: { Accept: "application/json", ...init.headers } });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("network", null, null, "The server did not answer.");
  }
  if (response.status === 204) return undefined as T; // no body (a disconnect)
  if (response.ok) return (await response.json()) as T;
  const body = await response.json().catch(() => null);
  const { code, message, retryAfter } = detailOf(body);
  throw new ApiError(response.status >= 500 ? "server" : "client", response.status, code, message, retryAfter);
}

/** POST a JSON body; the user is the server's local user, so no user id is ever sent. */
export const postJson = <T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> =>
  send<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });

/** PUT, PATCH or DELETE with an optional JSON body (the model picker, the account profile). */
export const sendJson = <T>(method: "PUT" | "PATCH" | "DELETE", path: string, body?: unknown): Promise<T> =>
  send<T>(path, body === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

/** POST one file as multipart form data (field `file`). */
export function postFile<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return send<T>(path, { method: "POST", body: form });
}

/** POST a file plus text fields as multipart form data (the CAS statement and its unlock password). */
export function postForm<T>(path: string, file: File, fields: Record<string, string>): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  return send<T>(path, { method: "POST", body: form });
}

/** GET a JSON body. Network failure, 4xx and 5xx become distinct ApiError kinds; the user is the server's local user. */
export async function getJson<T>(path: string, params: Params = {}, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
  return send<T>(query.size ? `${path}?${query}` : path, { signal });
}
