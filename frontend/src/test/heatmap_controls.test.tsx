import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HeatmapControls } from "../features/heatmap/HeatmapControls";
import { useUiStore } from "../state/store";

describe("HeatmapControls", () => {
  it("updates zustand heatmapHour and metric when interacted with", () => {
    useUiStore.setState({ heatmapHour: 0, heatmapMetric: "overall", isPlaying: false });
    render(
      <HeatmapControls startUtc="2026-12-22T14:00:00Z" originOffsetSeconds={-21600} />,
    );

    const slider = screen.getByRole("slider");
    fireEvent.change(slider, { target: { value: "18" } });
    expect(useUiStore.getState().heatmapHour).toBe(18);
    expect(screen.getByText("+18 hr forecast")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Wind" }));
    expect(useUiStore.getState().heatmapMetric).toBe("wind");
  });
});
