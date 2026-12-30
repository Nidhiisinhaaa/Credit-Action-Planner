from django.http import JsonResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle

from .engine import build_plan
from .explain import explain as explain_plan
from .profiles import build_profiles
from .serializers import ExplainRequestSerializer, PlanInputSerializer, plan_to_dict, to_plan_input


class ExplainPerIP(AnonRateThrottle):
    scope = "explain_ip"  # 5 per minute per client IP (settings)


class ExplainPerDay(SimpleRateThrottle):
    scope = "explain_day"  # total for the whole app per day, below the Groq free limit

    def get_cache_key(self, request, view):
        return "throttle_explain_day"


def healthz(request):
    """Render health check: no database, no LLM, always fast."""
    return JsonResponse({"status": "ok"})


@api_view(["GET"])
def profiles(request):
    return Response(build_profiles(timezone.localdate()))


@api_view(["POST"])
def plan(request):
    # "today" may be sent for reproducible demos and tests; otherwise use the IST date.
    raw_today = request.data.get("today") if isinstance(request.data, dict) else None
    today_field = PlanInputSerializer().fields["today"]
    try:
        today = today_field.to_internal_value(raw_today) if raw_today else timezone.localdate()
    except Exception:
        return Response({"today": ["Enter today as YYYY-MM-DD."]},
                        status=status.HTTP_400_BAD_REQUEST)

    serializer = PlanInputSerializer(data=request.data, context={"today": today})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = {k: v for k, v in serializer.validated_data.items() if k != "today"}
    try:
        result = build_plan(to_plan_input(data, today))
    except ValueError as exc:  # engine is the last line of defence
        return Response({"non_field_errors": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
    return Response(plan_to_dict(result))


@api_view(["POST"])
def explain(request):
    """Plain-language wording for a finished plan. Never fails: template text as fallback."""
    serializer = ExplainRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    def allow_call() -> bool:
        # Counted only when a real LLM call is about to happen. Per-IP first, then the daily total.
        return all(t().allow_request(request, None) for t in (ExplainPerIP, ExplainPerDay))

    return Response(explain_plan(data["plan"], data["language"], allow_call=allow_call))
