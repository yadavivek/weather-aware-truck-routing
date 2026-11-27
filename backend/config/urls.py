from django.urls import path

from truck import api

urlpatterns = [
    path("api/v1/health/", api.Health.as_view()),
    path("api/v1/geocode/", api.Geocode.as_view()),
    path("api/v1/routes/analyze/", api.Analyze.as_view()),
    path("api/v1/weather/forecast/", api.Forecast.as_view()),
    path("api/v1/weather/corridor/", api.Corridor.as_view()),
]
