export function formatDuration(seconds: number): string {
  const totalMin = Math.round(seconds / 60);
  const h = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  if (h === 0) return `${m}m`;
  if (m === 0) return `${h}h`;
  return `${h}h ${m}m`;
}

export function formatOffsetZone(offsetSeconds: number): string {
  switch (offsetSeconds) {
    case -18000:
      return "EST";
    case -14400:
      return "EDT";
    case -21600:
      return "CST";
    case -25200:
      return "MST";
    case -28800:
      return "PST";
    case 0:
      return "UTC";
    default: {
      const sign = offsetSeconds >= 0 ? "+" : "-";
      const absH = Math.floor(Math.abs(offsetSeconds) / 3600);
      return `UTC${sign}${absH}`;
    }
  }
}

export function formatLocalTime(isoUtc: string, offsetSeconds: number): string {
  const baseMs = Date.parse(isoUtc);
  if (Number.isNaN(baseMs)) return isoUtc;
  const shifted = new Date(baseMs + offsetSeconds * 1000);
  const day = shifted.toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
  const time = shifted.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "UTC",
  });
  return `${day}, ${time} ${formatOffsetZone(offsetSeconds)}`;
}

export function toLocalDateTimeInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

export function defaultNextFullHour(): Date {
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  return d;
}

export function weatherCodeLabel(code: number | null): string {
  if (code === null || code === undefined) return "Unknown";
  if (code === 0) return "Clear";
  if (code <= 3) return "Cloudy";
  if (code <= 49) return "Fog";
  if (code <= 59) return "Drizzle";
  if (code <= 69) return "Rain";
  if (code <= 79) return "Snow";
  if (code <= 84) return "Rain showers";
  if (code <= 86) return "Snow showers";
  return "Storm";
}
