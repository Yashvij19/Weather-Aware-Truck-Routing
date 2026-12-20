import type { AnalyzeRequest, AnalyzeResponse, ApiErrorPayload, Place } from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api";

export class ApiError extends Error {
  code: string;
  status: number;
  details?: Record<string, unknown>;

  constructor(code: string, message: string, status: number, details?: Record<string, unknown>) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

async function parseJson<T>(res: Response): Promise<T> {
  const data = (await res.json()) as T | ApiErrorPayload;
  if (!res.ok) {
    const err = (data as ApiErrorPayload)?.error;
    throw new ApiError(
      err?.code ?? "internal_error",
      err?.message ?? `Request failed (${res.status})`,
      res.status,
      err?.details,
    );
  }
  return data as T;
}

export async function searchPlaces(query: string, signal?: AbortSignal): Promise<Place[]> {
  const url = `${API_BASE}/geocode?q=${encodeURIComponent(query)}`;
  const res = await fetch(url, { signal });
  const data = await parseJson<{ results: Place[] }>(res);
  return data.results;
}

export async function analyzeTrip(
  payload: AnalyzeRequest,
  signal?: AbortSignal,
): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
  return parseJson<AnalyzeResponse>(res);
}

export async function fetchAnalysisById(
  id: string,
  signal?: AbortSignal,
): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE}/analyses/${encodeURIComponent(id)}`, { signal });
  return parseJson<AnalyzeResponse>(res);
}
