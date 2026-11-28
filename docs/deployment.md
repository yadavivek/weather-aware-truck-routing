# Hosting and submission

## Container hosting

1. Build from the checked-in Dockerfiles or bring up both services with Compose. A public deployment can run the supplied Nginx image behind an HTTPS reverse proxy. Its API proxy resolves a service named `backend` on the private network. Adjust the host binding in Compose as required by the hosting platform.
2. Generate a Django secret and provide it through the host's secret settings. Set `DJANGO_ALLOWED_HOSTS` to the hostnames used by incoming requests and leave debug disabled. Terminate TLS at the hosting edge.
3. Configure a dedicated or self-hosted OSRM endpoint for expected usage via `OSRM_URL`. Set `WEATHERAPI_API_KEY` on the backend using a key from [WeatherAPI.com](https://www.weatherapi.com/pricing). The forecast integration requests three days and marks hours outside that coverage as unavailable. Geocoding uses Open-Meteo and supports `OPEN_METEO_GEOCODE_URL` and `OPEN_METEO_GEOCODE_API_KEY`. Set a suitable tile source and attribution before building the frontend. Avoid putting backend credentials in `VITE_*` variables.
4. Configure health checks against `/api/v1/health/`. The default cache and public router limiter are local to one process. Keep a single backend process for the supplied configuration. Before adding replicas, configure a shared Django cache and enforce provider quotas across workers so analysis IDs and limits still work.
5. Verify a fresh trip in the deployed UI, including autocomplete, route comparison, a checkpoint popup, and hour 48 on the timeline.

## Split hosting

Host the Vite `dist/` directory as a static SPA with an `index.html` fallback. Build it with `VITE_API_BASE_URL` set to the HTTPS backend origin. Set `CORS_ALLOWED_ORIGINS` to the exact frontend origin. Deploy the backend with the supplied Gunicorn command and the provider configuration above.

## Assessment submission

Push this workspace to the assessment GitHub repository, deploy using the host and provider accounts authorized for the assessment, and record the [walkthrough](loom-walkthrough.md). Submit the real GitHub URL, verified hosted URL and published Loom share URL.
