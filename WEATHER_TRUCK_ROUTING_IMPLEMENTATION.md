# Weather-Aware Truck Routing — Codex Implementation Prompt

> Source: Spotter Full Stack Developer Assessment (2-page PDF). Implement a working React + Django application. Prioritize correctness and clarity over extra features.

## Codex instructions

You are a senior full-stack engineer. Build this project end-to-end in the current repository. First inspect the repository, propose a concise implementation plan, and then implement it incrementally. Do not stop at scaffolding or pseudocode. Run tests and fix errors after each phase. Never claim deployment, successful tests, or API integrations without actually verifying them. Ask for credentials only when necessary, and never commit secrets.

## 1. Assessment requirements

Build a React + Django application helping truck drivers choose the safest route using weather, load weight, and travel time.

The user enters origin, destination, departure date/time, and load weight. The app must:

1. Generate **three route options** using a routing API.
2. Sample weather at **10, 25, or 50-mile** intervals using each checkpoint's **estimated arrival time**.
3. Calculate weather risk using the exact rules below.
4. Recommend a route balancing weather risk and travel time.
5. Show routes, checkpoints, risk levels, ETAs, and summaries on an interactive map.
6. Show a weather heatmap along the trip corridor with a **0–48-hour forecast slider**.

Third-party routing, geocoding, and weather APIs are allowed; building a routing engine is not required.

### Exact risk thresholds

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind | <25 mph | 25–34 mph | 35–44 mph | 45–54 mph | >=55 mph |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

Apply the following load-dependent wind overrides:
- Wind >=55 mph: **No Travel** for any load.
- Wind 45–54 mph and load >30,000 lb: **No Travel**.
- Wind 35–44 mph and load >40,000 lb: **Severe**.

Take the maximum applicable condition risk for each checkpoint. Assign numeric scores Low=0, Moderate=1, High=2, Severe=3, No Travel=4. Define and test unambiguous numeric boundary handling for decimal observations; do not leave classification gaps.

### Exact route ranking priorities

Use **lexicographic ordering**, not an arbitrary weighted score:
1. Fewest Severe miles.
2. Fewest High miles.
3. Lowest average risk.
4. Shortest travel time.

**Additional implementation safety policy (not explicitly in the assessment):** flag routes with No Travel segments prominently, avoid labeling them safe, and prefer a route without No Travel segments when one exists. Document this policy separately from the assessment's exact ranking priorities, and test both behaviors.

## 2. Recommended technology

**Frontend:** React + TypeScript + Vite, Tailwind CSS, TanStack Query, Axios, MapLibre GL JS, Lucide React, Recharts, Vitest, React Testing Library.

**Backend:** Python 3.12+, Django 5.x, Django REST Framework, django-cors-headers, httpx, pytest, pytest-django, Gunicorn.

**Providers:** An alternative-route-capable routing API (e.g., OpenRouteService), a geocoding provider, an hourly forecast provider (e.g., Open-Meteo), and compatible map tiles. Verify actual API capabilities, coverage, quota limits, truck-routing support, weather variable definitions, and licensing before choosing. Build provider adapters so integrations are replaceable.

**Deployment:** Docker Compose locally; documented frontend/backend hosting instructions. Never fabricate deployment links.

## 3. Frontend UX

Create a polished responsive logistics dashboard with a navy/white/teal theme and clear risk colors: green, yellow, orange, red, dark red; gray for unknown.

- **Trip form:** origin/destination autocomplete, departure date/time, load weight (lb), 10/25/50-mile checkpoint selector, Analyze Routes button, accessible validation.
- **Map:** three distinct alternative routes, highlighted recommendation, origin/destination markers, risk-colored checkpoint markers and route segments, click-to-inspect checkpoint popup, pan/zoom, map legend.
- **Route cards:** distance, duration, ETA, severe miles, high miles, average risk, No Travel status, recommendation explanation; clicking a card selects/highlights its route.
- **Weather timeline:** 0–48-hour slider with hour labels, corridor weather heatmap, selected forecast time, smooth transitions, weather legend.
- **States:** loading/progress, empty, error, unknown forecast, API quota, and responsive mobile layout.

Important: the heatmap slider represents forecast weather at the selected time; route recommendations use **weather at actual checkpoint ETAs**. Moving the slider must not silently recalculate the original recommendation.

## 4. Backend logic

### Routing
- Geocode origin/destination; validate coordinates.
- Request up to three genuinely distinct routes from the routing provider.
- Normalize geometry, distance, duration, and route legs/steps into a stable internal schema.
- If fewer than three real alternatives exist, explain this honestly; never invent routes.
- Clearly disclose if the provider lacks commercial truck restrictions.

### Checkpoints and ETAs
- Interpolate points along actual route geometry at the selected mile spacing.
- Include origin and destination, even on short routes.
- Track cumulative miles and ETA per checkpoint.
- Prefer routing duration/step information for ETA interpolation; document any approximation.
- Use timezone-aware timestamps.

### Weather
- Query weather at each checkpoint's **ETA**, not only current conditions.
- Normalize wind to mph and rain/snow intensity to inches/hour.
- Distinguish snowfall depth, snowfall rate, and snow-water equivalent; do not substitute incompatible measures.
- Document whether wind is sustained speed or gusts.
- Batch/cache calls, bound concurrency, handle timeouts, rate limits, and forecast coverage gaps.
- Missing required weather data must be marked **Unknown**, not Low risk.

### Risk aggregation
- Compute per-checkpoint risk and explanation.
- Assign risk to route segments using a documented checkpoint-to-segment method.
- Calculate Low/Moderate/High/Severe/No Travel **miles**, not just checkpoint counts.
- Ensure segment mile totals approximately equal total route miles.
- Calculate distance-weighted average risk = sum(segment risk score × segment miles) / route miles.
- Sort routes by the exact priorities above, with deterministic ties and separately documented No Travel safety policy.

### Heatmap
- Sample a documented geographic corridor around the trip routes.
- Show actual forecast samples/interpolated map visualization, with honest spatial resolution.
- Cache hourly corridor data and avoid excessive calls.
- Smoothly update the MapLibre layers as the 0–48-hour slider changes.

## 5. API contract

Implement and document these endpoints:

- `POST /api/v1/routes/analyze/`
- `GET /api/v1/geocode/`
- `GET /api/v1/weather/forecast/`
- `POST /api/v1/weather/corridor/`
- `GET /api/v1/health/`

Example analysis request:

```json
{
  "origin": {"latitude": 40.7128, "longitude": -74.0060},
  "destination": {"latitude": 39.9526, "longitude": -75.1652},
  "departure_time": "2026-11-21T10:00:00Z",
  "load_weight_lb": 35000,
  "checkpoint_interval_miles": 25
}
```

Example response shape (illustrative values only):

```json
{
  "recommended_route_id": "route-2",
  "recommendation_reason": "Lowest severe-risk mileage",
  "routes": [
    {
      "route_id": "route-2",
      "distance_miles": 110.5,
      "duration_minutes": 145,
      "average_risk": 1.2,
      "severe_miles": 0,
      "high_miles": 12.5,
      "no_travel_miles": 0,
      "checkpoints": [],
      "geometry": {}
    }
  ]
}
```

Add strict request validation, clear error schemas, useful HTTP status codes, structured logs, timeouts, and backend-only secret storage. Do not place business logic in Django views.

## 6. Suggested project structure

```text
weather-aware-truck-routing/
  frontend/
    src/
      api/
      components/
        TripForm/
        Map/
        RouteCards/
        WeatherTimeline/
        CheckpointDetails/
        RiskLegend/
      hooks/
      pages/Dashboard.tsx
      types/
      utils/
      App.tsx
      main.tsx
    Dockerfile
    package.json
  backend/
    config/
    apps/
      routing/
        api/
        services/
          routing_provider.py
          checkpoint_generator.py
          risk_calculator.py
          route_recommender.py
          route_analyzer.py
        tests/
      weather/
        api/
        services/
          weather_provider.py
          forecast_cache.py
          corridor_sampler.py
        tests/
      geocoding/
        api/
        services/
    manage.py
    requirements.txt
    Dockerfile
  docs/
    architecture.md
    risk-algorithm.md
    api-integration.md
    loom-walkthrough.md
  docker-compose.yml
  .env.example
  .gitignore
  README.md
```

## 7. Testing

Write and execute automated tests for:

- Exact wind/rain/snow boundaries, including decimal values.
- Wind 55 mph + any load => No Travel.
- Wind 48 mph + 35,000 lb => No Travel.
- Wind 40 mph + 45,000 lb => Severe.
- Wind 40 mph + 30,000 lb => High.
- Rain 1.2 in/hr => No Travel.
- Snow 3.5 in/hr => No Travel.
- All route ranking tie-breakers and No Travel policy.
- Checkpoint generation at 10/25/50 miles; short routes; endpoint inclusion; ETA interpolation.
- Segment distance conservation and weighted risk.
- Missing/expired forecast, routing errors, provider timeouts, and invalid inputs.
- Form validation, route selection, map display, loading/error states, and weather slider.

Use provider mocks only in automated tests and clearly marked demo mode. Normal operation must use actual APIs.

## 8. Implementation sequence

1. Inspect repository and create a concise plan.
2. Scaffold Django + React + Docker and configure environment.
3. Implement pure risk calculator and unit tests.
4. Implement checkpoint interpolation, segment risk aggregation, and deterministic recommender with tests.
5. Implement routing, geocoding, and weather provider adapters; validate real provider responses.
6. Implement DRF APIs and integration tests.
7. Build trip form, route comparison cards, and interactive MapLibre map.
8. Build corridor heatmap and 0–48-hour slider; optimize rendering.
9. Add robust loading/error/unknown-data handling and responsive design.
10. Run full tests, lint/typecheck, and Docker build; fix failures.
11. Finish README, architecture/risk/API documentation, deployment instructions, and a 5–10-minute Loom walkthrough script.

After each phase, summarize what changed, execute available checks, fix failures, and continue unless blocked by required credentials or a material design choice.

## 9. Acceptance criteria

- Input form works and validates inputs.
- Three real distinct routes are requested and displayed when available.
- 10/25/50-mile checkpoints and ETA-specific forecasts work.
- Risk and load rules exactly match the assessment.
- Distance-based risk summaries and route recommendation are correct.
- Interactive map shows routes, checkpoints, ETA/risk popups, and recommendation.
- Corridor heatmap and 0–48-hour slider work smoothly.
- Unknown/unavailable weather is never presented as safe.
- Automated tests pass; actual commands and results are reported.
- Local Docker startup and deployment instructions are documented.
- GitHub repository, hosted application, and 5–10-minute Loom walkthrough are prepared as submission deliverables; do not falsely claim they exist before creation.

## 10. Assessment scoring priorities

- **40%** Routes, weather, risk, and recommendation logic.
- **40%** UI, map, and heatmap smoothness/performance.
- **15%** Code quality.
- **5%** Documentation and walkthrough.

**Begin implementation now.**
