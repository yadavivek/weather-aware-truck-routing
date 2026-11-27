# Provider integration and HTTP API

## Providers

| Purpose | Service | Behavior |
|---|---|---|
| Routing | FOSSGIS OSRM driving API | Requests the default route and two alternatives with full GeoJSON and steps. The provider returns however many it can find. The adapter drops duplicate geometry at five decimal places. The public service allows at most one request per second and light usage. |
| Place search | Open-Meteo Geocoding, based on GeoNames | City and postal-code suggestions with region and country. Search starts at two characters and displays up to seven options. Street-level address search is outside this provider's scope. |
| Forecast | Open-Meteo global forecast API | Requests the current UTC day and the following seven days. Available series, weather models and grid resolution vary by location. The free endpoint is for noncommercial use, with a published 10,000 calls/day limit and shorter-window limits. Locations in a batch can count individually. |
| Basemap | OpenStreetMap raster tiles | Attribution is displayed on the map. The evaluation app uses normal on-demand requests with browser caching. Configure a production tile provider via `VITE_TILE_URL` and `VITE_TILE_ATTRIBUTION`. |

Primary provider references are [OSRM route options](https://project-osrm.org/docs/v5.24.0/api/), [FOSSGIS terms](https://routing.openstreetmap.de/about.html), [Open-Meteo geocoding documentation](https://open-meteo.com/en/docs/geocoding-api), [forecast definitions](https://open-meteo.com/en/docs), [Open-Meteo pricing and licensing](https://open-meteo.com/en/pricing), and [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/).

The default car profile uses OSM road data. Truck load affects wind risk only. The profile lacks commercial truck clearance, weight and access checks. For public or commercial hosting, configure provider endpoints with capacity and terms suitable for the intended traffic. Provider endpoints and Open-Meteo keys are backend environment variables. Public map tile settings are compiled into the frontend.

Weather values use sustained wind speed at 10 meters (mph), rain plus showers (mm converted to inches over one hour), and snowfall (cm converted to inches over one hour). Snowfall is new snow accumulation over the preceding hour, distinct from accumulated ground snow depth and from snow-water equivalent. Non-hourly checkpoint ETAs use the next UTC timestamp for the accumulation interval containing the ETA, with wind at that timestamp. Exact hourly requests use that timestamp directly. Past forecast hours, unavailable hours, and missing required readings return Unknown.

Routing responses are cached for 15 minutes, geocoding for 1 hour and hourly forecast series per coordinate rounded to three decimals for 20 minutes. A provider call has a four-second connect timeout and a 12-second per-operation timeout. Weather requests are deduplicated into batches of up to 40 locations. One batch at a time runs within a request, and each analysis accepts up to 600 checkpoints. The supplied server runs one worker with four threads. Logs include provider names and status codes without query parameters or credentials.

## Endpoints

All routes use `/api/v1/`. JSON coordinates use named `latitude` and `longitude` fields on input. Geometry and output position arrays use `[longitude, latitude]`. Timestamps include offsets or `Z`.

| Method and path | Request | Success response |
|---|---|---|
| `GET health/` | None | `{"status":"ok"}` |
| `GET geocode/` | Query `q`, 2–100 characters | `results` containing `id`, `label`, `latitude`, `longitude` |
| `POST routes/analyze/` | JSON trip below | Analysis ID, recommendation, route metrics, checkpoints, segments and notices |
| `GET weather/forecast/` | Query `latitude`, `longitude`, `time`; optional `load_weight_lb` | `time`, `coordinate`, `weather`, `risk`, `reason` |
| `POST weather/corridor/` | JSON `{"analysis_id":"<analysis UUID>"}` | `times` (49 timestamps), `spacing_miles`, `offset_miles`, `samples` containing `coordinate` and aligned `risks` |

Example trip. Use an actual upcoming date when replaying this request.

```json
{
  "origin": {"latitude": 40.7128, "longitude": -74.006},
  "destination": {"latitude": 39.9526, "longitude": -75.1652},
  "departure_time": "2026-11-21T10:00:00Z",
  "load_weight_lb": 35000,
  "checkpoint_interval_miles": 25
}
```

Departure may be up to seven days ahead, with five minutes of tolerance for form entry. Load must be finite and between 0 and 300,000 lb. Checkpoint spacing must be 10, 25 or 50 miles. The analysis reference is cached for up to one hour.

The analysis contains `analysis_id`, `recommended_route_id`, `recommendation_reason`, `alternative_notice`, `routing_notice` and `routes`. Each route contains `route_id`, `distance_miles`, `duration_minutes`, `eta`, `average_risk`, the six risk mileage totals, GeoJSON `geometry`, `checkpoints` and `segments`. Each checkpoint has `mile`, `coordinate`, `eta`, `risk`, `reason` and `weather`. Weather values are `wind_mph`, `rain_in_hr` and `snow_in_hr`. Each segment has `coordinates`, `miles` and `risk`. Unknown risk is represented by `null`.

Errors follow `{"error":{"code":"invalid_input","message":"Check the supplied fields.","fields":{...}}}`. The `fields` member is included for validation errors. Status codes include 400 for validation, 404 for an expired analysis, 422 for no routable connection or too many checkpoints, 429 for Django throttling, 502 for invalid or failed upstream responses, 503 for upstream quota or busy routing, and 504 for timeout.
