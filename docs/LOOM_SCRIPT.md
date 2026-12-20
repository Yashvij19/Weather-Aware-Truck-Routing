# Loom Walkthrough Script (5–10 minutes)

1. **(0:00–0:45)** Problem statement & overview of the completed UI.
2. **(0:45–2:00)** Demo: Enter Chicago → Denver, 42,000 lb, next hour departure. Highlight the 3 route corridors, recommendation banner, and route cards.
3. **(2:00–3:30)** Click checkpoints on the map and in the list. Explain ETA-based weather interpolation and a load-rule trigger (e.g., 45–54 mph wind with >30,000 lb load → No Travel).
4. **(3:30–5:00)** Compare routes side by side. Explain the priority order (No Travel → Severe → High → Avg risk → Duration → Distance). Adjust load weight and re-analyze to show the recommendation reacting.
5. **(5:00–6:30)** Heatmap & slider: Drag 0–48h, click Play, switch metrics (Overall / Wind / Rain / Snow). Explain why scrubbing makes zero network requests and zero React re-renders of the map (`setPaintProperty` inside `requestAnimationFrame`).
6. **(6:30–8:30)** Architecture walkthrough: `domain/`, `providers/`, `services/`, `api/`, grid snapping/caching, and the table-driven boundary tests.
7. **(8:30–9:30)** Assumptions, limitations (car-profile durations, ~7 mi weather grid, forecast horizon), and next steps (truck-specific routing, optimal departure window).
