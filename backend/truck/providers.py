import hashlib
import json
import logging
import os
from datetime import UTC, datetime
from math import ceil, isfinite
from threading import Lock
from time import monotonic, sleep

import httpx
from django.core.cache import cache

from .checkpoints import Route

log = logging.getLogger("truck")
WEATHER_FIELDS = ("wind_speed_10m", "rain", "showers", "snowfall")
BATCH_SIZE = 40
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


def weather_grid(points):
    points = list(dict.fromkeys(map(grid_key, points)))
    base = os.getenv("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
    api_key = os.getenv("OPEN_METEO_API_KEY")
    keys = {p: cache_key("forecast", f"{base}:{p}") for p in points}
    cached = cache.get_many(keys.values())
    result = {p: cached[key] for p, key in keys.items() if key in cached}
    missing = [p for p in points if p not in result]
    deadline = monotonic() + 75
    for start in range(0, len(missing), BATCH_SIZE):
        if monotonic() > deadline:
            raise ProviderError("provider_timeout", "Weather sampling timed out. Try wider spacing.", 504)
        batch = missing[start:start + BATCH_SIZE]
        params = {
            "latitude": ",".join(str(p[1]) for p in batch),
            "longitude": ",".join(str(p[0]) for p in batch),
            "hourly": ",".join(WEATHER_FIELDS),
            "wind_speed_unit": "mph",
            "timeformat": "unixtime",
            "timezone": "GMT",
            "forecast_days": 8,
        }
        if api_key:
            params["apikey"] = api_key
        data = fetch("Weather", base, params)
        rows = data if isinstance(data, list) else [data]
        if len(rows) != len(batch):
            raise ProviderError("provider_payload", "Weather returned an unexpected number of locations.")
        for point, row in zip(batch, rows):
            try:
                hourly = row["hourly"]
                units = row["hourly_units"]
                hours = hourly["time"]
                columns = []
                for field, expected_unit in zip(WEATHER_FIELDS, ("mp/h", "mm", "mm", "cm")):
                    values = hourly.get(field)
                    if values is not None and units.get(field) != expected_unit:
                        raise ValueError("Unexpected forecast units")
                    columns.append(values if values is not None else [None] * len(hours))
                series = dict(zip(hours, zip(*columns, strict=True), strict=True))
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ProviderError("provider_payload", "Weather returned an invalid hourly series.") from exc
            result[point] = series
            cache.set(keys[point], series, 1200)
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
