from bisect import bisect_left
from dataclasses import dataclass
from datetime import timedelta
from itertools import accumulate
from math import asin, cos, radians, sin, sqrt

METERS_PER_MILE = 1609.344


@dataclass(frozen=True)
class Route:
    coordinates: tuple
    meters: float
    seconds: float
    steps: tuple = ()  # (start vertex, end vertex, seconds)


def distance(a, b):
    lon1, lat1 = map(radians, a)
    lon2, lat2 = map(radians, b)
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371009 * 2 * asin(sqrt(min(1, h)))


def interpolate(a, b, fraction):
    if fraction == 0:
        return list(a)
    if fraction == 1:
        return list(b)
    delta_lon = (b[0] - a[0] + 180) % 360 - 180
    return [(a[0] + delta_lon * fraction + 180) % 360 - 180, a[1] + (b[1] - a[1]) * fraction]


def checkpoints(route, departure, interval):
    points = route.coordinates
    edges = [distance(a, b) for a, b in zip(points, points[1:])]
    geometry_meters = sum(edges)
    if geometry_meters <= 0 or route.meters <= 0:
        raise ValueError("Route has no measurable geometry")
    miles = route.meters / METERS_PER_MILE
    positions = list(accumulate((edge / geometry_meters * miles for edge in edges), initial=0))
    positions[-1] = miles
    durations = [0.0] * len(edges)
    covered = set()
    for start, end, seconds in route.steps:
        length = sum(edges[start:end])
        if length > 0:
            for i in range(start, end):
                durations[i] += seconds * edges[i] / length
                covered.add(i)
    if any(edge > 0 and i not in covered for i, edge in enumerate(edges)) or not sum(durations):
        durations = edges
    scale = route.seconds / sum(durations)
    elapsed = list(accumulate((value * scale for value in durations), initial=0))
    elapsed[-1] = route.seconds

    result = []
    for mile in [0, *range(interval, int(miles) + 1, interval), miles]:
        if result and mile <= result[-1]["mile"] + 1e-9:
            continue
        right = bisect_left(positions, mile)
        left = max(0, right - 1)
        span = positions[right] - positions[left]
        fraction = (mile - positions[left]) / span if span else 0
        coord = interpolate(points[left], points[right], fraction)
        seconds = elapsed[left] + fraction * (elapsed[right] - elapsed[left])
        if mile == miles:
            coord, seconds = list(points[-1]), route.seconds
        result.append({"mile": mile, "coordinate": coord, "eta": departure + timedelta(seconds=seconds),
                       "vertex_after": right})
    return result


def summarize(route, samples):
    miles_by_risk = [0.0] * 5
    unknown = 0.0
    segments = []
    for start, end in zip(samples, samples[1:]):
        scores = (start["risk"], end["risk"])
        if 4 in scores:
            risk = 4
        elif None in scores:
            risk = None
        else:
            risk = max(scores)
        miles = end["mile"] - start["mile"]
        if risk is None:
            unknown += miles
        else:
            miles_by_risk[risk] += miles
        interior = route.coordinates[start["vertex_after"]:end["vertex_after"]]
        coordinates = [start["coordinate"], *map(list, interior), end["coordinate"]]
        segments.append({"risk": risk, "miles": miles, "coordinates": coordinates})
    total = samples[-1]["mile"]
    average = sum(score * miles for score, miles in enumerate(miles_by_risk)) / total if not unknown else None
    return dict(zip(("low_miles", "moderate_miles", "high_miles", "severe_miles", "no_travel_miles"),
                    miles_by_risk)) | {"unknown_miles": unknown, "average_risk": average, "segments": segments}
