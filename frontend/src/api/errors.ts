// The error contract (docs/ERROR-HANDLING.md), mirrored on the client.

export interface FieldIssue {
  field: string;
  issue: string;
}

export interface ApiError {
  code: string;
  message: string;
  status: number;
  details?: FieldIssue[];
  requestId?: string;
}

// A Result union: the client never throws to components -- it returns ok|error.
export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; error: ApiError };

// Turn a non-2xx response body into a typed ApiError.
export function normalizeError(body: unknown, status: number): ApiError {
  const err = (body as { error?: Partial<ApiError> })?.error;
  if (err && typeof err.code === "string") {
    return {
      code: err.code,
      message: err.message ?? "Request failed.",
      status: err.status ?? status,
      details: err.details,
      requestId: err.requestId ?? (err as { request_id?: string }).request_id,
    };
  }
  return { code: "UNKNOWN_ERROR", message: "Unexpected server response.", status };
}

// Map a stable error code to how the UI should treat it.
export type Treatment = "fields" | "retry" | "config" | "generic";

export function treatmentFor(code: string): Treatment {
  switch (code) {
    case "VALIDATION_ERROR":
      return "fields";
    case "PROVIDER_UNAVAILABLE":
    case "NETWORK_ERROR":
      return "retry";
    case "PROVIDER_CONFIG_ERROR":
      return "config";
    default:
      return "generic";
  }
}
