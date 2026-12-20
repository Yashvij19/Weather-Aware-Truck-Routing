# Weather Risk Rules

## Base Thresholds (evaluated highest level downward)

| Condition | Low (0) | Moderate (1) | High (2) | Severe (3) | No Travel (4) |
|---|---|---|---|---|---|
| **Wind (mph)** | `< 25` | `25 – <35` | `35 – <45` | `45 – <55` | `>= 55` |
| **Rain (in/hr)** | `< 0.10` | `0.10 – <0.25` | `0.25 – <0.50` | `0.50 – <=1.00` | `> 1.00` |
| **Snow (in/hr)** | `< 0.5` | `0.5 – <1.0` | `1.0 – <2.0` | `2.0 – <=3.0` | `> 3.0` |

Rounding before comparison: wind to 1 decimal, rain and snow to 2 decimals.
Overall base level = `max(wind_level, rain_level, snow_level)`.

## Truck Load Rules (applied after base level; can only raise risk)

1. `wind >= 55 mph` → **No Travel** (any load).
2. `45 <= wind < 55 mph` and `load_lb > 30,000` → **No Travel**.
3. `35 <= wind < 45 mph` and `load_lb > 40,000` → at least **Severe**.

## Worked Examples

1. **Wind 47.0 mph, Rain 0.00 in/hr, Snow 0.00 in/hr, Load 34,000 lb**
   - Base level: Wind 47.0 mph → **Severe**
   - Load rule 2 fires (`45 <= 47 < 55` and `34,000 > 30,000`) → **No Travel**
2. **Wind 40.0 mph, Rain 0.05 in/hr, Snow 0.00 in/hr, Load 40,000 lb vs 40,001 lb**
   - At `40,000 lb`: strictly greater rule does not fire → **High**
   - At `40,001 lb`: rule 3 fires → raised to **Severe**
3. **Wind 18.0 mph, Rain 0.00 in/hr, Snow 3.10 in/hr, Load 12,000 lb**
   - Wind is Low, Snow `3.10 > 3.0` → **No Travel** (snow governs)

## Recommendation Priority Order

Ascending is better; pairwise tolerance comparisons:
1. `no_travel_miles` (tolerance `0.5 mi`)
2. `severe_miles` (tolerance `1.0 mi`)
3. `high_miles` (tolerance `1.0 mi`)
4. `avg_risk` (tolerance `0.02`)
5. `duration_s` (tolerance `300 s / 5 min`)
6. `distance_mi` (final tie-break)
