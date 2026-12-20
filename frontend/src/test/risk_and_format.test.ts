import { describe, expect, it } from "vitest";
import { formatDuration, formatOffsetZone } from "../lib/format";
import {
  RISK_COLORS,
  buildCircleColorExpression,
  buildHeatmapWeightExpression,
} from "../lib/risk";

describe("formatters", () => {
  it("formats durations cleanly", () => {
    expect(formatDuration(1800)).toBe("30m");
    expect(formatDuration(3600)).toBe("1h");
    expect(formatDuration(5520)).toBe("1h 32m");
  });

  it("maps US timezone offsets", () => {
    expect(formatOffsetZone(-18000)).toBe("EST");
    expect(formatOffsetZone(-21600)).toBe("CST");
    expect(formatOffsetZone(-25200)).toBe("MST");
    expect(formatOffsetZone(-28800)).toBe("PST");
  });
});

describe("risk expressions", () => {
  it("builds heatmap weight expression for overall risk and wind", () => {
    const overall = buildHeatmapWeightExpression("overall", 14);
    expect(overall[0]).toBe("interpolate");
    expect(overall[2]).toEqual(["get", "r14"]);

    const wind = buildHeatmapWeightExpression("wind", 6);
    expect(wind[2]).toEqual(["get", "w6"]);
  });

  it("builds circle color expression with single-source risk colors", () => {
    const expr = buildCircleColorExpression("overall", 3);
    expect(expr[0]).toBe("match");
    expect(expr).toContain(RISK_COLORS.severe);
    expect(expr).toContain(RISK_COLORS.no_travel);
  });
});
