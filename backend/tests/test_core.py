from datetime import UTC, datetime
import unittest

from truck.checkpoints import METERS_PER_MILE, Route, checkpoints, summarize
from truck.recommend import recommend
from truck.risk import Weather, assess


class ScoringTests(unittest.TestCase):
    def test_boundaries(self):
        cases = (
            ("wind_mph", [(24.99, 0), (25, 1), (34.99, 1), (35, 2), (44.99, 2),
                          (45, 3), (54.99, 3), (55, 4)]),
            ("rain_in_hr", [(.099, 0), (.1, 1), (.249, 1), (.25, 2), (.499, 2),
                            (.5, 3), (1, 3), (1.2, 4)]),
            ("snow_in_hr", [(.49, 0), (.5, 1), (.99, 1), (1, 2), (1.99, 2), (2, 3),
                            (3, 3), (3.5, 4)]),
        )
        for variable, values in cases:
            for value, expected in values:
                with self.subTest(variable=variable, value=value):
                    weather = Weather(**(vars(Weather(0, 0, 0)) | {variable: value}))
                    self.assertEqual(assess(weather, 30_000)[0], expected)

    def test_load_and_maximum(self):
        for wind, load, expected in [(55, 1, 4), (55, 90000, 4), (48, 35000, 4),
                                      (48, 30000, 3), (40, 45000, 3), (40, 40000, 2),
                                      (40, 30000, 2)]:
            self.assertEqual(assess(Weather(wind, 0, 0), load)[0], expected)
        self.assertEqual(assess(Weather(55, .5, 2), 1)[0], 4)
        self.assertIsNone(assess(None, 1)[0])

    def test_checkpoints_and_segments(self):
        route = Route(((0, 0), (1, 0), (2, 0)), METERS_PER_MILE * 100, 3600,
                      ((0, 1, 2700), (1, 2, 900)))
        departure = datetime(2026, 11, 21, tzinfo=UTC)
        for interval in (10, 25, 50):
            samples = checkpoints(route, departure, interval)
            self.assertEqual([s["mile"] for s in samples], list(range(0, 101, interval)))
            self.assertEqual(samples[-1]["coordinate"], [2, 0])
            self.assertEqual((samples[50 // interval]["eta"] - departure).seconds, 2700)
        samples = checkpoints(route, departure, 50)
        for sample, score in zip(samples, (0, 2, 3)):
            sample["risk"] = score
        summary = summarize(route, samples)
        self.assertEqual(summary["high_miles"] + summary["severe_miles"], 100)
        self.assertEqual(summary["average_risk"], 2.5)
        samples[0]["risk"] = None
        self.assertIsNone(summarize(route, samples)["average_risk"])
        samples[1]["risk"] = 4
        self.assertEqual(summarize(route, samples)["no_travel_miles"], 100)
        short = Route(((0, 0), (0.01, 0)), 1000, 45)
        self.assertEqual(len(checkpoints(short, departure, 50)), 2)

    def test_weighted_risk_with_short_final_segment(self):
        route = Route(((0, 0), (1, 0)), METERS_PER_MILE * 55, 3600)
        samples = checkpoints(route, datetime(2026, 11, 21, tzinfo=UTC), 25)
        self.assertEqual([sample["mile"] for sample in samples], [0, 25, 50, 55])
        for sample, risk in zip(samples, (0, 0, 0, 3)):
            sample["risk"] = risk
        result = summarize(route, samples)
        self.assertEqual(result["low_miles"], 50)
        self.assertEqual(result["severe_miles"], 5)
        self.assertAlmostEqual(result["average_risk"], 15 / 55)

    def test_lexicographic_order_and_policy(self):
        fields = ["severe_miles", "high_miles", "average_risk", "duration_minutes"]
        base = dict.fromkeys(fields, 2) | {"no_travel_miles": 0, "unknown_miles": 0}
        for i, field in enumerate(fields):
            first = base | dict.fromkeys(fields[i + 1:], 3) | {field: 1, "route_id": "z"}
            second = base | {"route_id": "a"}
            self.assertEqual(recommend([second, first])[0], "z")
        self.assertEqual(recommend([base | {"route_id": "z"}, second])[0], "a")
        unsafe = base | {"route_id": "unsafe", "no_travel_miles": 1, "severe_miles": 0}
        self.assertEqual(recommend([unsafe, second])[0], "a")
        self.assertIn("Every option", recommend([unsafe])[1])
