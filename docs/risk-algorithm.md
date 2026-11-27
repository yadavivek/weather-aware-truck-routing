# Risk algorithm

Intervals are half-open at internal precipitation boundaries, so the higher category owns the shared value. The assessment's strict upper limits for Severe include exactly 1 in/hr of rain and 3 in/hr of snow.

| Score | Risk | Sustained wind (mph) | Rain (in/hr) | Snowfall (in/hr) |
|---|---|---|---|---|
| 0 | Low | 0 ≤ x < 25 | 0 ≤ x < 0.10 | 0 ≤ x < 0.5 |
| 1 | Moderate | 25 ≤ x < 35 | 0.10 ≤ x < 0.25 | 0.5 ≤ x < 1 |
| 2 | High | 35 ≤ x < 45 | 0.25 ≤ x < 0.50 | 1 ≤ x < 2 |
| 3 | Severe | 45 ≤ x < 55 | 0.50 ≤ x ≤ 1 | 2 ≤ x ≤ 3 |
| 4 | No Travel | x ≥ 55 | x > 1 | x > 3 |

- From 45 up to 55 mph, a load above 30,000 lb elevates wind risk to No Travel.
- From 35 up to 45 mph, a load above 40,000 lb elevates wind risk to Severe.
- At 55 mph and higher, every load is No Travel.
- A complete checkpoint score is the maximum condition score. A missing, nonfinite or negative required reading makes the checkpoint Unknown.

For each interval between checkpoints, use the worse endpoint score. A known No Travel endpoint sets the segment to No Travel even when coverage at the other endpoint is missing. Otherwise, either endpoint being Unknown makes the segment Unknown. The line between checkpoint coordinates retains the provider's intervening geometry.

Each segment contributes its actual cumulative mile difference. Low, Moderate, High, Severe, No Travel and Unknown miles add up to the route's total. With complete segment classification, average risk is the sum of segment score × segment miles divided by total route miles. With any Unknown segment mileage, average risk is null.

## Assessment ranking

Sort ascending by Severe miles, then High miles, then distance-weighted average risk, then travel time. A null average follows a known average when the first two criteria tie. Route ID breaks a complete tie deterministically. The recommendation reason reports the first criterion that distinguishes the top two options.

## Additional No Travel policy

First prefer candidates with zero identified No Travel miles over candidates with any identified No Travel miles. Apply the assessment ordering within each group. When every route has No Travel mileage, the first route in the ranking carries an explicit warning. Unknown mileage and incomplete forecasts are shown in the dashboard and the applicable recommendation explanation.
