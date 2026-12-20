import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { Recommendation } from "../../api/types";

interface RecommendationBannerProps {
  recommendation: Recommendation;
  notices: string[];
}

export function RecommendationBanner({ recommendation, notices }: RecommendationBannerProps) {
  const displayName = recommendation.recommended_route_id.replace("route-", "Route ");

  return (
    <div className="space-y-2">
      {recommendation.all_blocked ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-300 bg-red-50 p-3 text-red-900"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" aria-hidden="true" />
          <div className="text-xs leading-relaxed">
            <p className="font-bold">All routes cross No Travel conditions</p>
            <p className="mt-0.5">{recommendation.warning}</p>
            <p className="mt-1 text-red-800">{recommendation.reason}</p>
          </div>
        </div>
      ) : (
        <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-emerald-950">
          <CheckCircle2
            className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600"
            aria-hidden="true"
          />
          <div className="text-xs leading-relaxed">
            <p className="font-bold">Recommended: {displayName}</p>
            <p className="mt-0.5 text-emerald-900">{recommendation.reason}</p>
          </div>
        </div>
      )}

      {notices.map((notice) => (
        <div
          key={notice}
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900"
        >
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      ))}
    </div>
  );
}
