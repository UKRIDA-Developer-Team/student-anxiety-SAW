from rest_framework import status
from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisRun, Project
from .serializers import AnalysisRunCreateSerializer, AnalysisRunSerializer
from .services.runner import execute_run


class AnalysisRunCreateView(APIView):
    """POST .../projects/{id}/analysis/run/ — run SAW and persist the result."""

    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        project = get_object_or_404(
            Project, id=kwargs["project_id"], owner=request.user
        )
        serializer = AnalysisRunCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            run = execute_run(
                project=project,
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

    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "run_id"
    lookup_field = "pk"

    def get_queryset(self):
        return AnalysisRun.objects.filter(project__owner=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        run = self.get_object()
        return Response(
            {
                "run_id": run.id,
                "generated_at": run.finished_at or run.created_at,
                "ranking": (run.result or {}).get("ranking", []),
            }
        )


class ProjectAnalysisRunListView(ListAPIView):
    serializer_class = AnalysisRunSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return AnalysisRun.objects.filter(
            project_id=self.kwargs["project_id"], project__owner=self.request.user
        )


class AnalysisRunDetailView(RetrieveAPIView):
    serializer_class = AnalysisRunSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "run_id"

    def get_queryset(self):
        return AnalysisRun.objects.filter(project__owner=self.request.user)
