export type RiskLevelKey =
  | "low"
  | "moderate"
  | "high"
  | "severe"
  | "no_travel"
  | "unknown";

export type CheckpointInterval = "auto" | 10 | 25 | 50;
export type HeatmapMetric = "overall" | "wind" | "rain" | "snow";

export interface Place {
  id: string;
  label: string;
  lat: number;
  lon: number;
}

export interface LocationInput {
  label: string;
  lat: number;
  lon: number;
}

export interface AnalyzeRequest {
  origin: LocationInput;
  destination: LocationInput;
  departure_time: string;
  load_weight_lb: number;
  checkpoint_interval_mi: CheckpointInterval;
}

export interface WeatherInfo {
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  temp_f: number | null;
  weather_code: number | null;
}

export interface RiskInfo {
  level: Exclude<RiskLevelKey, "unknown">;
  wind: Exclude<RiskLevelKey, "unknown">;
  rain: Exclude<RiskLevelKey, "unknown">;
  snow: Exclude<RiskLevelKey, "unknown">;
  drivers: string[];
}

export interface Checkpoint {
  index: number;
  lat: number;
  lon: number;
  distance_mi: number;
  mile_marker: number;
  eta_utc: string;
  utc_offset_seconds: number;
  weather: WeatherInfo | null;
  risk: RiskInfo | null;
}

export interface RouteMetrics {
  distance_mi: number;
  duration_s: number;
  departure_utc: string;
  arrival_utc: string;
  miles_by_level: Record<Exclude<RiskLevelKey, "unknown">, number>;
  unknown_miles: number;
  avg_risk: number;
  max_level: RiskLevelKey;
  worst_checkpoint_index: number | null;
}

export interface RouteResult {
  id: string;
  label: string;
  labels: string[];
  summary: string;
  geometry: string; // polyline6
  metrics: RouteMetrics;
  checkpoints: Checkpoint[];
}

export interface Recommendation {
  recommended_route_id: string;
  ranking: string[];
  reason: string;
  tradeoff: {
    vs_fastest_extra_minutes: number;
    severe_miles_avoided: number;
    no_travel_miles_avoided: number;
  };
  all_blocked: boolean;
  warning: string | null;
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
}

export interface HeatmapPayload {
  hours: number;
  start_utc: string;
  points: HeatmapPoint[];
  risk: number[][];
  wind: number[][];
  rain: number[][];
  snow: number[][];
  temp_f: (number | null)[][];
}

export interface AnalyzeResponse {
  analysis_id: string;
  input: AnalyzeRequest;
  meta: {
    interval_mi: number;
    routes_returned: number;
    generated_at: string;
    weather_source: string;
    wind_metric: string;
    truck_duration_factor: number;
    notices: string[];
  };
  recommendation: Recommendation;
  routes: RouteResult[];
  heatmap: HeatmapPayload;
}

export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}
