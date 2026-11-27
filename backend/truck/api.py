from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from math import isfinite

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from .providers import ProviderError, geocode
from .services import analyze, corridor, forecast


def handle_exception(exc, context):
    if isinstance(exc, ProviderError):
        return Response({"error": {"code": exc.code, "message": str(exc)}}, status=exc.status)
    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, serializers.ValidationError):
            response.data = {"error": {"code": "invalid_input", "message": "Check the supplied fields.",
                                       "fields": response.data}}
        else:
            response.data = {"error": {"code": getattr(exc, "default_code", "request_error"),
                                       "message": str(getattr(exc, "detail", "Request failed."))}}
    return response


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            extra = set(data) - set(self.fields)
            if extra:
                raise serializers.ValidationError({name: "Unexpected field." for name in sorted(extra)})
        return super().to_internal_value(data)


class FiniteFloat(serializers.FloatField):
    def to_internal_value(self, data):
        if isinstance(data, bool):
            raise serializers.ValidationError("Enter a number.")
        value = super().to_internal_value(data)
        if not isfinite(value):
            raise serializers.ValidationError("Enter a finite number.")
        return value


class AwareDateTime(serializers.DateTimeField):
    def enforce_timezone(self, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise serializers.ValidationError("Include a timezone offset or Z.")
        return value.astimezone(UTC)


class Point(StrictSerializer):
    latitude = FiniteFloat(min_value=-90, max_value=90)
    longitude = FiniteFloat(min_value=-180, max_value=180)


class AnalyzeInput(StrictSerializer):
    origin = Point()
    destination = Point()
    departure_time = AwareDateTime()
    load_weight_lb = FiniteFloat(min_value=0, max_value=300000)
    checkpoint_interval_miles = serializers.ChoiceField(choices=(10, 25, 50))

    def validate(self, data):
        if data["origin"] == data["destination"]:
            raise serializers.ValidationError({"destination": "Select a different destination."})
        now = datetime.now(UTC)
        if not now - timedelta(minutes=5) <= data["departure_time"] <= now + timedelta(days=7):
            raise serializers.ValidationError({"departure_time": "Choose a departure between now and seven days from now."})
        return data


class SearchInput(StrictSerializer):
    q = serializers.CharField(min_length=2, max_length=100)


class CorridorInput(StrictSerializer):
    analysis_id = serializers.UUIDField()


class ForecastInput(Point):
    time = AwareDateTime()
    load_weight_lb = FiniteFloat(min_value=0, max_value=300000, required=False)


def validate(kind, data):
    serializer = kind(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class Health(APIView):
    throttle_classes = []

    def get(self, request):
        return Response({"status": "ok"})


class Analyze(APIView):
    def post(self, request):
        return Response(analyze(validate(AnalyzeInput, request.data)))


class Geocode(APIView):
    def get(self, request):
        return Response({"results": geocode(validate(SearchInput, request.query_params)["q"])})


class Forecast(APIView):
    def get(self, request):
        return Response(forecast(validate(ForecastInput, request.query_params)))


class Corridor(APIView):
    def post(self, request):
        return Response(corridor(validate(CorridorInput, request.data)["analysis_id"]))
