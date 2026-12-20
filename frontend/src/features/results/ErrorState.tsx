import { AlertCircle, RotateCcw } from "lucide-react";
import { ApiError } from "../../api/client";

interface ErrorStateProps {
  error: Error;
  onRetry: () => void;
}

export function ErrorState({ error, onRetry }: ErrorStateProps) {
  const code = error instanceof ApiError ? error.code : "unknown_error";
  const friendlyHint =
    code === "weather_provider_error"
      ? "The weather forecast service is temporarily unavailable."
      : code === "no_route_found"
        ? "Try choosing two drivable locations within the United States."
        : code === "rate_limited"
          ? "Too many requests. Wait a moment and try again."
          : null;

  return (
    <div
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-900"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-bold">Could not analyze trip</p>
          <p>{error.message}</p>
          {friendlyHint && <p className="text-red-800">{friendlyHint}</p>}
          <button
            type="button"
            onClick={onRetry}
            className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-red-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-100"
          >
            <RotateCcw className="h-3 w-3" aria-hidden="true" />
            Retry
          </button>
        </div>
      </div>
    </div>
  );
}
