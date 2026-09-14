from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisRun
from .serializers import AnalysisRunCreateSerializer, AnalysisRunSerializer
from .services.runner import execute_run


class AnalysisRunCreateView(APIView):
    """POST .../analysis/run/ — run SAW (+ insights) and persist the result."""

    def post(self, request, *args, **kwargs):
        serializer = AnalysisRunCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            run = execute_run(
                project=data["project"],
                source_type=data["source_type"],
                dataset_rows=data.get("dataset_rows"),
                dataset_reference=data.get("dataset_reference"),
                alternative_ids=data.get("alternative_ids"),
                criteria_ids=data.get("criteria_ids"),
                recommendation_threshold=data.get("recommendation_threshold"),
            )
        except ValueError as exc:
            # Raised before any AnalysisRun could be created (e.g. no
            # criteria configured at all) — nothing to persist.
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        out = AnalysisRunSerializer(run).data
        http_status = (
            status.HTTP_201_CREATED
            if run.status == AnalysisRun.Status.COMPLETED
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        return Response(out, status=http_status)


class AnalysisRunResultsView(RetrieveAPIView):
    """GET .../analysis/runs/{id}/results/ — fetch a stored run's results."""

    queryset = AnalysisRun.objects.all()
    serializer_class = AnalysisRunSerializer
    lookup_url_kwarg = "run_id"
    lookup_field = "pk"
