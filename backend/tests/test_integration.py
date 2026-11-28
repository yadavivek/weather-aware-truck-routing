from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import httpx
from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from truck.checkpoints import METERS_PER_MILE, Route
from truck.providers import fetch, grid_key, observation, routing, weather_grid, ProviderError


class ProviderTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("truck.providers.fetch")
    def test_alternatives_normalized_and_duplicates_removed(self, upstream):
        coords = [[0, 0], [0.5, 0], [1, 0]]
        item = {"distance": 100000, "duration": 3600, "geometry": {"coordinates": coords},
                "legs": [{"steps": [{"geometry": {"coordinates": coords[:2]}, "duration": 3000},
                                    {"geometry": {"coordinates": coords[1:]}, "duration": 600}]}]}
        alternatives = [item, item]
        for latitude in (.1, -.1):
            alternatives.append(item | {"geometry": {"coordinates": [[0, 0], [.5, latitude], [1, 0]]}})
        upstream.return_value = {"code": "Ok", "routes": alternatives}
        result = routing((0, 0), (1, 0))
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].steps, ((0, 1, 3000), (1, 2, 600)))
        self.assertEqual(upstream.call_args.args[-1]["alternatives"], 2)
        self.assertEqual(routing((0, 0), (1, 0)), result)
        upstream.assert_called_once()

    @patch.dict("os.environ", {"WEATHERAPI_API_KEY": "test-key"})
    @patch("truck.providers.fetch")
    def test_weather_units_eta_and_cache(self, upstream):
        hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        upstream.return_value = {"forecast": {"forecastday": [{"hour": [
            {"time_epoch": int(hour.timestamp()), "wind_mph": 10, "precip_mm": 0},
            {"time_epoch": int(hour.timestamp()) + 3600, "wind_mph": 48,
             "precip_mm": 25.4, "snow_cm": 2.54},
        ]}]}}
        point = (10.54321, 20.1234)
        grid = weather_grid([point, point])
        self.assertEqual(upstream.call_args.args[-1], {
            "key": "test-key", "q": "20.123,10.543", "days": 3,
        })
        sample = observation(grid, point, hour + timedelta(minutes=15))
        self.assertEqual(sample.wind_mph, 48)
        self.assertEqual(sample.rain_in_hr, 1)
        self.assertEqual(sample.snow_in_hr, 1)
        for time in (hour - timedelta(hours=1), hour, hour + timedelta(days=14)):
            self.assertIsNone(observation(grid, point, time))
        self.assertEqual(weather_grid([point]), grid)
        upstream.assert_called_once()

    @patch("truck.providers.httpx.get")
    def test_timeout_quota_and_no_route(self, call):
        call.side_effect = httpx.ReadTimeout("timeout")
        with self.assertRaises(ProviderError) as error:
            fetch("Weather", "https://example.com", {})
        self.assertEqual(error.exception.status, 504)
        call.side_effect = None
        call.return_value = httpx.Response(429)
        with self.assertRaises(ProviderError) as error:
            fetch("Weather", "https://example.com", {})
        self.assertEqual(error.exception.code, "provider_quota")
        call.return_value = httpx.Response(400, json={"code": "NoSegment"})
        with self.assertRaises(ProviderError) as error:
            fetch("Routing", "https://example.com", {})
        self.assertEqual(error.exception.status, 422)


class EndpointTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.departure = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        self.body = {"origin": {"latitude": 40, "longitude": -75},
                     "destination": {"latitude": 41, "longitude": -75},
                     "departure_time": self.departure.isoformat(), "load_weight_lb": 35000,
                     "checkpoint_interval_miles": 25}

    def test_validation_and_health(self):
        self.assertEqual(self.client.get("/api/v1/health/").json(), {"status": "ok"})
        for values in ({"checkpoint_interval_miles": 12}, {"load_weight_lb": -1},
                       {"departure_time": self.departure.replace(tzinfo=None).isoformat()},
                       {"origin": {"latitude": 95, "longitude": -75}},
                       {"origin": {"latitude": "nan", "longitude": -75}}, {"extra": 1}):
            response = self.client.post("/api/v1/routes/analyze/", self.body | values, format="json")
            self.assertEqual(response.status_code, 400, response.content)
            self.assertEqual(response.json()["error"]["code"], "invalid_input")
        response = self.client.get("/api/v1/geocode/", {"q": "x"})
        self.assertEqual(response.status_code, 400)

    @patch("truck.api.geocode")
    def test_geocode(self, geocoder):
        geocoder.return_value = [{"id": "a", "label": "Test place", "latitude": 40, "longitude": -75}]
        self.assertEqual(self.client.get("/api/v1/geocode/", {"q": "Test"}).json()["results"][0]["label"],
                         "Test place")

    @patch("truck.services.weather_grid")
    @patch("truck.services.routing")
    def test_analysis_uses_eta_and_corridor_uses_forecast_hour(self, router, weather):
        router.return_value = [Route(((-75, 40), (-75, 41)), METERS_PER_MILE * 50, 7200)]
        epoch = int(self.departure.timestamp())

        def grid(points):
            return {grid_key(p): {epoch: (5, 0, 0, 0), epoch + 3600: (48, 0, 0, 0)} for p in points}

        weather.side_effect = grid
        response = self.client.post("/api/v1/routes/analyze/", self.body, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        result = response.json()
        route = result["routes"][0]
        self.assertEqual([point["risk"] for point in route["checkpoints"]], [0, 4, None])
        self.assertEqual(route["no_travel_miles"], 50)
        self.assertEqual(route["average_risk"], 4)
        self.assertIn("1 distinct", result["alternative_notice"])
        self.assertEqual(result["recommended_route_id"], route["route_id"])
        response = self.client.post("/api/v1/weather/corridor/",
                                    {"analysis_id": result["analysis_id"]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        forecast = response.json()
        self.assertEqual(len(forecast["times"]), 49)
        self.assertEqual(len(forecast["samples"][0]["risks"]), 49)
        departure_index = [datetime.fromisoformat(t) for t in forecast["times"]].index(self.departure)
        self.assertEqual(forecast["samples"][0]["risks"][departure_index:departure_index + 2], [0, 4])

    @patch("truck.services.weather_grid", return_value={})
    def test_unknown_point_and_expired_analysis(self, weather):
        response = self.client.get("/api/v1/weather/forecast/",
                                   {"latitude": 40, "longitude": -75, "time": self.departure.isoformat()})
        self.assertIsNone(response.json()["risk"])
        response = self.client.post("/api/v1/weather/corridor/",
                                    {"analysis_id": "3a3b66fa-73a6-48d2-9d9d-dbabab138bae"}, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "analysis_expired")

    @patch("truck.services.routing", side_effect=ProviderError("no_route", "No route found.", 422))
    def test_routing_error(self, router):
        response = self.client.post("/api/v1/routes/analyze/", self.body, format="json")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), {"error": {"code": "no_route", "message": "No route found."}})
