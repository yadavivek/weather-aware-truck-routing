from dataclasses import dataclass
from math import isfinite

LEVELS = ("Low", "Moderate", "High", "Severe", "No Travel")


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


def assess(weather: Weather | None, load: float):
    if weather is None or any(not isfinite(v) or v < 0 for v in vars(weather).values()):
        return None, "Required forecast data is unavailable"

    wind, rain, snow = weather.wind_mph, weather.rain_in_hr, weather.snow_in_hr
    wind_score = sum(wind >= threshold for threshold in (25, 35, 45, 55))
    if wind_score == 3 and load > 30_000:
        wind_score, wind_reason = 4, "Wind and load above 30,000 lb"
    elif wind_score == 2 and load > 40_000:
        wind_score, wind_reason = 3, "Wind and load above 40,000 lb"
    else:
        wind_reason = "Sustained wind"
    conditions = (
        (wind_score, wind_reason),
        (sum((rain >= .1, rain >= .25, rain >= .5, rain > 1)), "Rain"),
        (sum((snow >= .5, snow >= 1, snow >= 2, snow > 3)), "Snowfall"),
    )
    worst = max(score for score, _ in conditions)
    return worst, ", ".join(reason for score, reason in conditions if score == worst)
