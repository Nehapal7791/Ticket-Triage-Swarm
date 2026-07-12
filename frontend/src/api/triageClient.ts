import type { BatchReport } from "../types";
import { type ApiResult, normalizeError } from "./errors";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

// Runs the full batch. Returns a Result -- never throws to the caller.
export async function runTriage(): Promise<ApiResult<BatchReport>> {
  try {
    const res = await fetch(`${BASE_URL}/api/v1/triage/run`, { method: "POST" });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      return { ok: false, error: normalizeError(body, res.status) };
    }
    return { ok: true, data: body as BatchReport };
  } catch {
    return {
      ok: false,
      error: { code: "NETWORK_ERROR", message: "Can't reach the server.", status: 0 },
    };
  }
}
