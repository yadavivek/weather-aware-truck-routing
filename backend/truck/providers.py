import hashlib
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from math import ceil, isfinite
from threading import Lock
from time import monotonic, sleep

import httpx
from django.core.cache import cache

from .checkpoints import Route

log = logging.getLogger("truck")
WEATHER_API_FORECAST = "https://api.weatherapi.com/v1/forecast.json"
PUBLIC_OSRM = "https://routing.openstreetmap.de/routed-car"
_routing_lock = Lock()
_last_public_route = float("-inf")


class ProviderError(Exception):
    def __init__(self, code, message, status=502):
        super().__init__(message)
        self.code, self.status = code, status


def fetch(provider, url, params):
    try:
        response = httpx.get(url, params=params, timeout=httpx.Timeout(12, connect=4),
                             headers={"User-Agent": "WeatherAwareTruckRouting/1.0"})
        log.info(json.dumps({"event": "provider_response", "provider": provider,
                             "status": response.status_code}))
        if response.status_code == 429:
            raise ProviderError("provider_quota", f"{provider} rate limit reached. Try again later.", 503)
        if provider == "Routing" and response.status_code in (400, 404):
            try:
                code = response.json().get("code")
            except ValueError:
                code = None
            if code in ("NoRoute", "NoSegment"):
                raise ProviderError("no_route", "No routable road connection exists for these locations.", 422)
        if provider == "Weather" and response.status_code in (401, 403):
            error = response.json().get("error", {})
            if error.get("code") == 2007:
                raise ProviderError("provider_quota", "WeatherAPI.com quota reached. Try again after it resets.", 503)
            raise ProviderError("provider_config", "WeatherAPI.com rejected the configured API key or plan.", 503)
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException as exc:
        raise ProviderError("provider_timeout", f"{provider} timed out.", 504) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("provider_error", f"{provider} is unavailable.") from exc


def route_payload(base, path):
    global _last_public_route
    url = f"{base}/route/v1/driving/{path}"
    params = {"alternatives": 2, "overview": "full", "geometries": "geojson", "steps": "true"}
    if base != PUBLIC_OSRM:
        return fetch("Routing", url, params)
    # The public service allows at most one request per second.
    if not _routing_lock.acquire(timeout=5):
        raise ProviderError("routing_busy", "The public routing service is busy. Try again shortly.", 503)
    try:
        remaining = 1 - (monotonic() - _last_public_route)
        if remaining > 0:
            sleep(remaining)
        _last_public_route = monotonic()
        return fetch("Routing", url, params)
    finally:
        _routing_lock.release()


def cache_key(namespace, value):
    return f"{namespace}:" + hashlib.sha256(value.encode()).hexdigest()


def routing(origin, destination):
    base = os.getenv("OSRM_URL", PUBLIC_OSRM).rstrip("/")
    path = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in (origin, destination))
    key = cache_key("route", f"{base}/{path}")
    cached = cache.get(key)
    if cached is not None:
        return cached
    payload = route_payload(base, path)
    if isinstance(payload, dict) and payload.get("code") in ("NoRoute", "NoSegment"):
        raise ProviderError("no_route", "No road route found.", 422)
    try:
        routes, seen = [], set()
        for item in payload["routes"]:
            coords = tuple(tuple(p) for p in item["geometry"]["coordinates"])
            signature = tuple(tuple(round(v, 5) for v in point) for point in coords)
            meters, seconds = float(item["distance"]), float(item["duration"])
            if signature in seen or len(set(coords)) < 2 or not meters or not seconds:
                continue
            if not all(len(p) == 2 and abs(p[0]) <= 180 and abs(p[1]) <= 90 for p in coords):
                raise ValueError("Invalid route coordinates")
            if not all(isfinite(v) and v > 0 for v in (meters, seconds)):
                raise ValueError("Invalid route metrics")
            steps = []
            cursor = 0
            for leg in item.get("legs", []):
                for step in leg.get("steps", []):
                    step_coords = tuple(tuple(p) for p in step["geometry"]["coordinates"])
                    end = cursor + len(step_coords) - 1
                    if end > cursor and coords[cursor:end + 1] == step_coords:
                        duration = float(step["duration"])
                        if not isfinite(duration) or duration < 0:
                            raise ValueError("Invalid step duration")
                        steps.append((cursor, end, duration))
                    cursor = max(cursor, end)
            routes.append(Route(coords, meters, seconds, tuple(steps)))
            seen.add(signature)
            if len(routes) == 3:
                break
    except (KeyError, TypeError, ValueError) as exc:
        raise ProviderError("provider_payload", "Routing returned an invalid response.") from exc
    if not routes:
        raise ProviderError("no_route", "No distinct routable geometry was returned.", 422)
    cache.set(key, routes, 900)
    return routes


def geocode(query):
    base = os.getenv("OPEN_METEO_GEOCODE_URL", "https://geocoding-api.open-meteo.com/v1/search")
    key = cache_key("geocode", f"{base}:{query.casefold()}")
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = {"name": query, "count": 7, "language": "en", "format": "json"}
    if api_key := os.getenv("OPEN_METEO_GEOCODE_API_KEY"):
        params["apikey"] = api_key
    data = fetch("Geocoding", base, params)
    try:
        results = [{"id": str(row["id"]),
                    "label": ", ".join(dict.fromkeys(row[k] for k in ("name", "admin1", "country") if row.get(k))),
                    "latitude": row["latitude"], "longitude": row["longitude"]}
                   for row in data.get("results", [])
                   if abs(row["latitude"]) <= 90 and abs(row["longitude"]) <= 180]
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise ProviderError("provider_payload", "Geocoding returned an invalid response.") from exc
    cache.set(key, results, 3600)
    return results


def grid_key(point):
    return tuple(round(v, 3) for v in point)


def weather_forecast(point, api_key):
    longitude, latitude = point
    data = fetch("Weather", WEATHER_API_FORECAST, {
        "key": api_key,
        "q": f"{latitude},{longitude}",
        "days": 3,
    })
    try:
        return {
            hour["time_epoch"]: (hour.get("wind_mph"), hour.get("precip_mm"), 0, hour.get("snow_cm"))
            for day in data["forecast"]["forecastday"]
            for hour in day["hour"]
        }
    except (AttributeError, KeyError, TypeError) as exc:
        raise ProviderError("provider_payload", "Weather returned an invalid hourly series.") from exc


def weather_grid(points):
    keys = {point: cache_key("weatherapi-forecast", str(point)) for point in map(grid_key, points)}
    cached = cache.get_many(keys.values())
    result = {point: cached[key] for point, key in keys.items() if key in cached}
    missing = keys.keys() - result.keys()
    if not missing:
        return result

    api_key = os.getenv("WEATHERAPI_API_KEY", "").strip()
    if not api_key:
        raise ProviderError("provider_config", "Weather forecast requires WEATHERAPI_API_KEY.", 503)

    with ThreadPoolExecutor(max_workers=min(8, len(missing))) as executor:
        forecasts = {executor.submit(weather_forecast, point, api_key): point for point in missing}
        try:
            for forecast in as_completed(forecasts, timeout=75):
                point = forecasts[forecast]
                result[point] = forecast.result()
                cache.set(keys[point], result[point], 1200)
        except TimeoutError as exc:
            raise ProviderError("provider_timeout", "Weather sampling timed out. Try wider spacing.", 504) from exc
        finally:
            for forecast in forecasts:
                forecast.cancel()
    return result


def observation(grid, point, when, now=None):
    from .risk import Weather

    now = now or datetime.now(UTC)
    if when < now.replace(minute=0, second=0, microsecond=0):
        return None
    hour = ceil(when.timestamp() / 3600) * 3600
    values = grid.get(grid_key(point), {}).get(hour)
    if values is None or any(not isinstance(v, (float, int)) or not isfinite(v) or v < 0 for v in values):
        return None
    wind, rain, showers, snow = values
    return Weather(wind, (rain + showers) / 25.4, snow / 2.54)
