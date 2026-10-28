from rest_framework import status
from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisRun, Project
from .serializers import AnalysisRunCreateSerializer, AnalysisRunSerializer
from .services.runner import execute_run
from .services import scoring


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


class AssessmentResultView(APIView):
    """POST /api/v1/analysis/assess/ - assess student using Opsi B model."""
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = request.data or {}
        try:
            answers = data.get("answers") if isinstance(data, dict) else None
            if isinstance(answers, dict) and answers:
                from apps.core.models import Question

                factors = {}
                symptoms = {}
                for code, value in answers.items():
                    try:
                        q = Question.objects.filter(code=str(code), is_active=True).first()
                        if not q:
                            continue
                        val = float(value)
                        if q.question_type == "symptom":
                            key = (q.factor_key or q.code).lower()
                            if "anxiety" in key:
                                symptoms["anxiety_score"] = val
                            elif "burnout" in key:
                                symptoms["burnout_score"] = val
                            elif "stress" in key:
                                symptoms["stress_level"] = val
                            else:
                                symptoms[key] = val
                        else:
                            key = q.factor_key or code
                            factors[key] = val
                    except Exception:
                        continue
                mapped = {"factors": factors, "symptoms": symptoms}
                result = scoring.assess_student(**mapped)
            else:
                result = scoring.assess_student(data)

            import uuid

            run_id = uuid.uuid4()
            try:
                request.session[f"assessment_result_{run_id}"] = result
                request.session.modified = True
            except Exception:
                pass
            result_out = dict(result)
            result_out["run_id"] = str(run_id)
            result_out["redirect_url"] = f"/result/{run_id}/"
            return Response(result_out, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)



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


class PublicAssessmentResultView(APIView):
    """GET /api/v1/analysis/results/public/<uuid>/ - public access to session-stored assessment result."""
    permission_classes = [AllowAny]

    def get(self, request, run_id=None, *args, **kwargs):
        result = None
        try:
            result = request.session.get(f"assessment_result_{run_id}")
        except Exception:
            result = None
        if not result:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        out = dict(result)
        out["run_id"] = str(run_id)
        out["generated_at"] = out.get("generated_at")
        return Response(out, status=status.HTTP_200_OK)
