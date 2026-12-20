import { create } from "zustand";
import type { HeatmapMetric } from "../api/types";

export interface LayerToggles {
  heatmap: boolean;
  checkpoints: boolean;
  routeRiskColouring: boolean;
}

export interface UiState {
  selectedRouteId: string | null;
  hoveredRouteId: string | null;
  heatmapHour: number;
  heatmapMetric: HeatmapMetric;
  isPlaying: boolean;
  layers: LayerToggles;
  selectedCheckpoint: { routeId: string; index: number } | null;
  setSelectedRouteId: (id: string | null) => void;
  setHoveredRouteId: (id: string | null) => void;
  setHeatmapHour: (hour: number) => void;
  setHeatmapMetric: (metric: HeatmapMetric) => void;
  setIsPlaying: (playing: boolean) => void;
  toggleLayer: (layer: keyof LayerToggles) => void;
  setSelectedCheckpoint: (cp: { routeId: string; index: number } | null) => void;
  resetForNewAnalysis: (recommendedRouteId: string) => void;
}

export const useUiStore = create<UiState>((set) => ({
  selectedRouteId: null,
  hoveredRouteId: null,
  heatmapHour: 0,
  heatmapMetric: "overall",
  isPlaying: false,
  layers: {
    heatmap: true,
    checkpoints: true,
    routeRiskColouring: true,
  },
  selectedCheckpoint: null,
  setSelectedRouteId: (id) => set({ selectedRouteId: id, selectedCheckpoint: null }),
  setHoveredRouteId: (id) => set({ hoveredRouteId: id }),
  setHeatmapHour: (hour) => set({ heatmapHour: Math.max(0, Math.min(48, Math.round(hour))) }),
  setHeatmapMetric: (metric) => set({ heatmapMetric: metric }),
  setIsPlaying: (playing) => set({ isPlaying: playing }),
  toggleLayer: (layer) =>
    set((s) => ({ layers: { ...s.layers, [layer]: !s.layers[layer] } })),
  setSelectedCheckpoint: (cp) => set({ selectedCheckpoint: cp }),
  resetForNewAnalysis: (recommendedRouteId) =>
    set({
      selectedRouteId: recommendedRouteId,
      hoveredRouteId: null,
      heatmapHour: 0,
      isPlaying: false,
      selectedCheckpoint: null,
    }),
}));
