from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from math import asin, atan2, ceil, cos, degrees, radians, sin
from uuid import uuid4

from django.core.cache import cache

from .checkpoints import METERS_PER_MILE, checkpoints, summarize
from .providers import ProviderError, observation, routing, weather_grid
from .recommend import recommend
from .risk import assess

MAX_CHECKPOINTS = 600


def coordinate(point):
    return point["longitude"], point["latitude"]


def analyze(data):
    routes = routing(coordinate(data["origin"]), coordinate(data["destination"]))
    departure, load, interval = (data[k] for k in ("departure_time", "load_weight_lb", "checkpoint_interval_miles"))
    if sum(ceil(route.meters / METERS_PER_MILE / interval) + 1 for route in routes) > MAX_CHECKPOINTS:
        raise ProviderError("checkpoint_limit", "This trip exceeds the forecast sampling limit. Increase checkpoint spacing or shorten the trip.", 422)
    samples_by_route = [checkpoints(route, departure, interval) for route in routes]
    now = datetime.now(UTC)
    grid = weather_grid(s["coordinate"] for samples in samples_by_route for s in samples
                        if now.replace(minute=0, second=0, microsecond=0) <= s["eta"] < now + timedelta(days=8))
    results = []
    for index, (route, samples) in enumerate(zip(routes, samples_by_route), 1):
        for sample in samples:
            weather = observation(grid, sample["coordinate"], sample["eta"], now)
            sample["weather"] = asdict(weather) if weather else None
            sample["risk"], sample["reason"] = assess(weather, load)
        summary = summarize(route, samples)
        for sample in samples:
            del sample["vertex_after"]
        results.append({
            "route_id": f"route-{index}", "distance_miles": samples[-1]["mile"],
            "duration_minutes": route.seconds / 60, "eta": samples[-1]["eta"],
            "geometry": {"type": "LineString", "coordinates": route.coordinates},
            "checkpoints": samples, **summary,
        })
    route_id, reason = recommend(results)
    analysis_id = str(uuid4())
    cache.set("analysis:" + analysis_id, (routes, load), 3600)
    return {"analysis_id": analysis_id, "recommended_route_id": route_id,
            "recommendation_reason": reason, "routes": results,
            "alternative_notice": (
                f"Routing returned {len(routes)} distinct route option{'s' if len(routes) != 1 else ''} of 3 requested."
                if len(routes) < 3 else None),
            "routing_notice": "Driving routes lack commercial truck clearance, weight and access checks."}


def offset(point, bearing, miles):
    lon, lat = map(radians, point)
    angle = miles * METERS_PER_MILE / 6371009
    heading = radians(bearing)
    target_lat = asin(sin(lat) * cos(angle) + cos(lat) * sin(angle) * cos(heading))
    target_lon = lon + atan2(sin(heading) * sin(angle) * cos(lat), cos(angle) - sin(lat) * sin(target_lat))
    return (degrees(target_lon) + 180) % 360 - 180, degrees(target_lat)


def corridor(analysis_id):
    cached = cache.get("analysis:" + str(analysis_id))
    if cached is None:
        raise ProviderError("analysis_expired", "Route analysis expired. Analyze the trip again.", 404)
    routes, load = cached
    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    times = [start + timedelta(hours=hour) for hour in range(49)]
    interval = max(25, ceil(max(route.meters for route in routes) / METERS_PER_MILE / 16))
    centerline = [sample["coordinate"] for route in routes for sample in checkpoints(route, start, interval)]
    points = {}
    for point in centerline:
        for candidate in [point, *(offset(point, bearing, 12) for bearing in (0, 90, 180, 270))]:
            key = tuple(round(value, 1) for value in candidate)
            points.setdefault(key, tuple(candidate))
    grid = weather_grid(points.values())
    return {
        "times": times, "spacing_miles": interval, "offset_miles": 12,
        "samples": [{"coordinate": point, "risks": [assess(observation(grid, point, time, start), load)[0]
                                                    for time in times]}
                    for point in points.values()],
    }


def forecast(data):
    point = coordinate(data)
    time = data["time"]
    weather = observation(weather_grid([point]), point, time)
    score, reason = assess(weather, data.get("load_weight_lb", 0))
    return {"time": time, "coordinate": point, "weather": asdict(weather) if weather else None,
            "risk": score, "reason": reason}
