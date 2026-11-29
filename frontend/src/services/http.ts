const BASE_URL: string = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly retryAfterSeconds?: number;
  readonly fieldErrors?: Record<string, string>;

  constructor(
    status: number,
    code: string,
    message: string,
    extra: { retryAfterSeconds?: number; fieldErrors?: Record<string, string> } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.retryAfterSeconds = extra.retryAfterSeconds;
    this.fieldErrors = extra.fieldErrors;
  }
}

type UnauthorizedListener = () => void;

/** Registruje poslucháča pre každé 401; vracia funkciu na odhlásenie odberu. */
const unauthorizedListeners = new Set<UnauthorizedListener>();
export function onUnauthorized(listener: UnauthorizedListener): () => void {
  unauthorizedListeners.add(listener);
  return () => {
    unauthorizedListeners.delete(listener);
  };
}

function credentialsMode(): RequestCredentials {
  if (!BASE_URL) return "same-origin";
  try {
    const origin = new URL(BASE_URL, window.location.href).origin;
    return origin === window.location.origin ? "same-origin" : "include";
  } catch {
    return "same-origin";
  }
}

function parseRetryAfter(value: string | null): number | undefined {
  if (!value) return undefined;
  const n = Number.parseInt(value, 10);
  return Number.isFinite(n) && n >= 0 ? n : undefined;
}

/** FastAPI 422: {detail: [{loc: [...], msg}]} -> mapa pole -> správa. */
function parseFieldErrors(detail: unknown): Record<string, string> | undefined {
  if (!Array.isArray(detail)) return undefined;
  const out: Record<string, string> = {};
  for (const item of detail) {
    if (typeof item !== "object" || item === null) continue;
    const { loc, msg } = item as { loc?: unknown; msg?: unknown };
    if (!Array.isArray(loc) || typeof msg !== "string") continue;
    const field = String(loc[loc.length - 1] ?? "");
    if (field && !(field in out)) out[field] = msg;
  }
  return Object.keys(out).length > 0 ? out : undefined;
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    body = undefined;
  }
  const retryAfterSeconds = parseRetryAfter(response.headers.get("Retry-After"));
  const obj = (typeof body === "object" && body !== null ? body : {}) as Record<string, unknown>;
  const err = obj.error as { code?: unknown; message?: unknown } | undefined;
  if (err && typeof err.code === "string") {
    return new ApiError(
      response.status,
      err.code,
      typeof err.message === "string" ? err.message : "",
      { retryAfterSeconds },
    );
  }
  const fieldErrors = response.status === 422 ? parseFieldErrors(obj.detail) : undefined;
  return new ApiError(
    response.status,
    response.status === 422 ? "validation_error" : "http_error",
    `HTTP ${response.status}`,
    { retryAfterSeconds, fieldErrors },
  );
}

export async function request<T>(
  method: "GET" | "POST" | "PATCH",
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const init: RequestInit = { method, credentials: credentialsMode(), signal };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, init);
  } catch {
    throw new ApiError(0, "network_error", "Server nie je dostupný.");
  }

  if (!response.ok) {
    const error = await toApiError(response);
    if (response.status === 401) {
      unauthorizedListeners.forEach((listener) => listener());
    }
    throw error;
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
