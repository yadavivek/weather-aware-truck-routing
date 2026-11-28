# WeatherRoute

Weather-aware trip planning with React, TypeScript, MapLibre, Django and Django REST Framework. Enter two cities or postal codes, a local departure time, a load weight and checkpoint spacing. The app compares up to three distinct driving routes using forecasts at their checkpoint ETAs. The 48-hour map overlay has an independent hourly forecast clock.

## Local startup

From the repository root, run:

```sh
cp .env.example .env
docker compose up --build
```

Open [the dashboard](http://localhost:8080). The Nginx container serves the React build and proxies `/api/` to Django. [Health](http://localhost:8080/api/v1/health/) checks that the API process is serving requests.

Set `WEATHERAPI_API_KEY` in `.env` for Docker Compose or export it before starting Django locally. Get a free key from [WeatherAPI.com](https://www.weatherapi.com/pricing). Try New York, NY to Philadelphia, PA, departing at the suggested time with a 35,000 lb load and 25 mi checkpoints. The actual route count and forecasts depend on the providers. The built-in driving profile lacks commercial truck clearance, weight and access checks.

## Run without Docker

With Python 3.12+ and Node 22+ installed, start Django in one terminal:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [Vite](http://localhost:5173). Vite proxies API calls to port 8000. For non-Docker development, export any backend overrides in the Django shell before starting Django. Set frontend overrides in the Vite environment before starting or building the frontend.

## Verification commands

```sh
cd backend
python manage.py test -v 2
python manage.py check
```

```sh
cd frontend
npm run test
npm run lint
npm run typecheck
npm run build
```

```sh
docker compose config --quiet
docker compose build
```

Provider fixtures are confined to automated tests. The browser tests use a MapLibre test double and check GeoJSON updates and interaction wiring.

## Verified locally

- Django passed 13 tests and its system check. Vitest passed four dashboard tests. ESLint, TypeScript, and the Vite production build passed.
- `docker compose up --build --wait` built both images and brought up the stack.
- A Chrome smoke test against the Compose stack used live place search, routing, forecasts and map tiles. New York to Philadelphia returned two alternatives with five checkpoints each and 29 corridor samples across 49 hourly frames. The test opened a checkpoint popup, matched its weather against the point forecast endpoint, selected an alternative, moved the timeline to hour 48 and checked the layout at 390 px.

## Project documentation

- [Implementation sequence and architecture](docs/architecture.md)
- [Risk thresholds, aggregation and ranking](docs/risk-algorithm.md)
- [API contract, providers and quotas](docs/api-integration.md)
- [Hosting and submission instructions](docs/deployment.md)
- [Eight-minute walkthrough script](docs/loom-walkthrough.md)
