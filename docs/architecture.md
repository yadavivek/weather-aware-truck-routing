# Architecture and implementation sequence

1. **Risk and checkpoint core.** `backend/truck/risk.py` implements decimal thresholds and strict load overrides. `checkpoints.py` apportions distance and time across the geometry and builds risk segments. `recommend.py` keeps the assessment tie-breakers and the No Travel policy explicit. The pure tests run with `python -m unittest tests.test_core` from `backend`.
2. **Live services.** `providers.py` normalizes OSRM GeoJSON and leg steps, Open-Meteo place search, and hourly forecast series. It centralizes timeouts, cache keys, provider HTTP errors, and structured upstream status logs. `services.py` combines providers with the risk core and samples the corridor.
3. **HTTP interface.** `api.py` validates and dispatches JSON requests and turns validation or provider failures into structured errors. Integration tests cover step normalization, multiple alternatives, weather units and ETA matching, cache hits, missing coverage, quota, timeouts, analysis expiry and validation.
4. **Dashboard.** `TripForm.tsx` debounces place searches, cancels stale calls, and supports keyboard selection. `RouteCards.tsx` compares metrics and selects the map route. `RouteMap.tsx` renders candidate lines and emphasizes the selected route with colored risk segments, checkpoints and popups.
5. **Forecast playback.** The browser fetches one corridor response per analysis and uses its 49 precomputed hourly risk frames. `WeatherTimeline.tsx` owns the controls. The map updates only the forecast GeoJSON sources while scrubbing. The analysis and selected route stay intact.
6. **Packaging.** Docker Compose starts Gunicorn and a static Nginx frontend. No persistent database or migrations are needed. The analysis reference and provider data live in the Django cache.

## Geometry and ETAs

The distance of each geometry edge is measured with the haversine formula. Edge lengths are scaled so cumulative mileage agrees with the provider's route distance. Checkpoints are interpolated on those edges, using longitude wrapping. The snapped route origin and destination are included, including for trips shorter than one interval.

OSRM's step geometries are matched to the full line. Each matched step's duration is apportioned by edge length within that step and then normalized to the route's total duration. If steps cannot describe every nonzero edge or their total duration is zero, time is allocated by distance along the entire route. All backend times are UTC. Estimates omit rest stops, weather-related speed adjustments and delays that the routing provider does not supply.

## Corridor resolution

The backend samples each route every 25 miles or at an interval of `ceil(longest_route_miles / 16)` when that is greater. It includes route endpoints and adds forecast points 12 miles north, south, east and west of each centerline sample. It deduplicates in 0.1° coordinate bins across routes, retaining the first actual point in each bin. The model grid underlying Open-Meteo is separate and varies by region and forecast model.

Hour zero is the start of the current UTC hour. The next 48 frames represent the next 48 hourly timestamps. Known samples render as soft overlapping colors in MapLibre. Unknown samples use gray dots. The blend is a visual approximation of sparse risk samples. Along-route checkpoints and risk segments remain tied to their ETAs.

## Performance and state

Route geometry, place search results and forecast series are cached separately. A corridor fetch can reuse weather already fetched for ETA analysis. Each request issues weather batches sequentially, with size and deadline limits. Route selection redraws only the necessary route sources. The map is lazy-loaded and slider updates are coalesced with the browser's animation frame callback.
