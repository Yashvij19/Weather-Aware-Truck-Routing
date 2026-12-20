import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import { analyzeTrip, searchPlaces } from "./client";
import type { AnalyzeRequest, AnalyzeResponse } from "./types";

export function useGeocode(query: string, enabled: boolean) {
  return useQuery({
    queryKey: ["geocode", query.trim().toLowerCase()],
    queryFn: ({ signal }) => searchPlaces(query, signal),
    enabled: enabled && query.trim().length >= 3,
    staleTime: 1000 * 60 * 60,
    retry: 1,
  });
}

export function useAnalyze(onSuccess?: (data: AnalyzeResponse) => void) {
  const abortRef = useRef<AbortController | null>(null);

  return useMutation({
    mutationFn: async (payload: AnalyzeRequest) => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      abortRef.current = controller;
      return analyzeTrip(payload, controller.signal);
    },
    onSuccess,
  });
}
