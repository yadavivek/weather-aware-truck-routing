from math import inf

PRIORITIES = (
    ("severe_miles", "Fewest Severe miles"),
    ("high_miles", "Fewest High miles"),
    ("average_risk", "Lowest distance-weighted average risk"),
    ("duration_minutes", "Shortest travel time"),
)


def assessment_key(route):
    return tuple(inf if route[key] is None else route[key] for key, _ in PRIORITIES)


def recommend(routes):
    ordered = sorted(routes, key=lambda r: (r["no_travel_miles"] > 0, *assessment_key(r), r["route_id"]))
    first = ordered[0]
    if len(ordered) == 1:
        reason = "Only available route"
    elif bool(first["no_travel_miles"]) != bool(ordered[1]["no_travel_miles"]):
        reason = "Preferred a route with no identified No Travel segments"
    else:
        reason = next((label for key, label in PRIORITIES if first[key] != ordered[1][key]),
                      "Forecast and travel metrics tied")
    if first["no_travel_miles"]:
        reason += ". Every option has No Travel segments"
    if first["unknown_miles"]:
        reason += ". Forecast coverage is incomplete"
    return first["route_id"], reason
