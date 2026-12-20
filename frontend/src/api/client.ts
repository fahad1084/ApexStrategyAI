import type { ApiErrorBody } from "../types/api";

/** Absolute (separate API host) or relative to this site (e.g. "/api/v1" when UI and API share a domain). */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000/api/v1";

/** Error raised for any failed API call; always carries a user-facing message. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly hint?: string;
  readonly requestId?: string;

  constructor(status: number, body: Partial<ApiErrorBody>) {
    super(body.message ?? "Request failed");
    this.name = "ApiError";
    this.status = status;
    this.code = body.code ?? "unknown_error";
    this.hint = body.hint ?? undefined;
    this.requestId = body.request_id ?? undefined;
  }

  /** True for "dependency missing" errors (no dataset / no trained model). */
  get isSetupProblem(): boolean {
    return this.status === 503;
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

function buildUrl(path: string, query?: Query): string {
  // The second argument only applies to a relative API_BASE_URL.
  const url = new URL(API_BASE_URL.replace(/\/$/, "") + path, window.location.origin);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  return url.toString();
}

export async function request<T>(
  path: string,
  options: { method?: "GET" | "POST"; query?: Query; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method: options.method ?? "GET",
      headers: options.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, {
      code: "network_error",
      message: "Cannot reach the ApexStrategy API.",
      hint: `Start the backend (cd backend && uvicorn app.main:app) and check ${API_BASE_URL}.`,
    });
  }

  if (!response.ok) {
    let body: Partial<ApiErrorBody> = {};
    try {
      const json = await response.json();
      body = json?.error ?? {};
    } catch {
      /* non-JSON error body */
    }
    if (!body.message) body.message = `Request failed with status ${response.status}`;
    if (response.status === 422 && body.details?.length) {
      body.message += ": " + body.details.map((d) => `${d.loc.slice(1).join(".")} ${d.msg}`).join("; ");
    }
    throw new ApiError(response.status, body);
  }
  return (await response.json()) as T;
}

export function toApiError(err: unknown): ApiError {
  if (err instanceof ApiError) return err;
  return new ApiError(0, { code: "client_error", message: err instanceof Error ? err.message : String(err) });
}
