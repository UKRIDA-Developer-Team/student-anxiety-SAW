import logging
import uuid

from django.db import DatabaseError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AnalysisRun, Project
from .serializers import (
    AnalysisRunCreateSerializer,
    AnalysisRunResultsSerializer,
    AnalysisRunSerializer,
)
from .services import scoring
from .services.recommendations import CATEGORY_LABELS
from .services.runner import execute_run

logger = logging.getLogger(__name__)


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
    serializer_class = AnalysisRunResultsSerializer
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


class AssessmentInputError(Exception):
    """Jawaban asesmen tidak dapat dipetakan ke faktor/gejala."""

    def __init__(self, detail, status_code=status.HTTP_400_BAD_REQUEST):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _persist_assessment_result(request, result, mapped, answers):
    """Simpan satu hasil asesmen ke tabel AssessmentResult (dashboard admin).

    `mapped` adalah hasil map_answers() bila asesmen datang dari kuesioner
    (jawaban per pertanyaan tersimpan), `answers` adalah payload mentah.
    Kegagalan DB ditangani pemanggil sehingga respons asesmen tidak terpengaruh.
    """
    from .models import AssessmentResult, ParameterSPK

    factors = (mapped or {}).get("factors") or {}
    symptoms = (mapped or {}).get("symptoms") or {}
    inputs = {}
    if mapped:
        for k, v in (answers or {}).items():
            try:
                inputs[str(k)] = float(v)
            except (TypeError, ValueError):
                continue  # nilai tidak numerik dilewati, sisanya tetap tersimpan

    user = request.user if getattr(request, "user", None) and request.user.is_authenticated else None
    try:
        param = ParameterSPK.objects.filter(is_active=True).first()
    except Exception:
        param = None

    return AssessmentResult.objects.create(
        user=user,
        parameter_version=param,
        inputs=inputs,
        factors=factors,
        symptoms=symptoms,
        V=result.get("V"),
        factor_scores=result.get("factor_scores") or {},
        factor_contributions=result.get("factor_contributions") or {},
        dominant_factors=result.get("dominant_factors") or [],
        S=result.get("S"),
        symptom_scores=result.get("symptom_scores") or {},
        decision_category=result.get("decision") or result.get("category") or "",
        override=bool(result.get("override")),
        override_reason=result.get("override_reason") or "",
        recommendations=result.get("recommendations") or [],
        warnings=result.get("warnings") or [],
    )


MAX_ASSESSMENT_RESULTS_IN_SESSION = 10


def _store_assessment_in_session(request, session_key, payload):
    """Simpan hasil asesmen ke sesi (untuk halaman /result/<id>/ publik).

    Jumlah entri dibatasi agar sesi tidak tumbuh tanpa batas: entri terlama
    dihapus ketika melebihi MAX_ASSESSMENT_RESULTS_IN_SESSION.
    """
    keys = list(request.session.get("assessment_run_ids") or [])
    request.session[session_key] = payload
    keys.append(session_key)
    while len(keys) > MAX_ASSESSMENT_RESULTS_IN_SESSION:
        request.session.pop(keys.pop(0), None)
    request.session["assessment_run_ids"] = keys
    request.session.modified = True


def map_answers(answers):
    """Petakan jawaban kuesioner (kode pertanyaan -> nilai) ke factors/symptoms."""
    from apps.core.models import Question

    try:
        questions = {
            question.code: question
            for question in Question.objects.filter(is_active=True)
        }
    except DatabaseError as exc:
        logger.exception("Bank pertanyaan asesmen tidak dapat dibaca")
        raise AssessmentInputError(
            "Bank pertanyaan asesmen belum tersedia. Jalankan migrasi apps.core.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if not questions:
        raise AssessmentInputError(
            "Bank pertanyaan asesmen belum diisi.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    factors = {}
    symptoms = {}
    for code, value in answers.items():
        question = questions.get(str(code))
        if question is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise AssessmentInputError(
                f"Nilai jawaban tidak valid untuk pertanyaan {code}."
            ) from exc

        key = (question.factor_key or question.code).lower()
        if question.question_type == question.QuestionType.SYMPTOM:
            if "anxiety" in key:
                symptoms["anxiety_score"] = number
            elif "burnout" in key:
                symptoms["burnout_score"] = number
            elif "stress" in key:
                symptoms["stress_level"] = number
            else:
                symptoms[key] = number
        else:
            factors[key] = number

    if not factors:
        raise AssessmentInputError(
            "Tidak ada jawaban faktor yang dikenali. Muat ulang halaman asesmen."
        )

    return {"factors": factors, "symptoms": symptoms}


class AssessmentResultView(APIView):
    """POST /api/v1/analysis/assess/ - assess student using Opsi B model."""
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = request.data if isinstance(request.data, dict) else {}
        answers = data.get("answers")

        try:
            if isinstance(answers, dict) and answers:
                mapped = map_answers(answers)
                result = scoring.assess_student(**mapped)
            else:
                mapped = None
                result = scoring.assess_student(data)
        except AssessmentInputError as exc:
            return Response({"detail": exc.detail}, status=exc.status_code)
        except (TypeError, ValueError) as exc:
            return Response(
                {"detail": f"Data asesmen tidak valid: {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception:
            logger.exception("Gagal menghitung hasil asesmen")
            return Response(
                {"detail": "Gagal menghitung hasil asesmen."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        payload = dict(result)
        payload["generated_at"] = timezone.now().isoformat()

        # Persist ke database untuk tabel "Aktivitas Responden Terbaru" dashboard
        # admin. Gagal penyimpanan tidak memengaruhi respons asesmen.
        try:
            _persist_assessment_result(request, result, mapped, answers)
        except Exception:
            logger.exception("Gagal menyimpan hasil asesmen ke database")

        run_id = uuid.uuid4()
        try:
            _store_assessment_in_session(request, f"assessment_result_{run_id}", payload)
        except Exception:
            # Hasil tetap dikembalikan; hanya tautan /result/<id>/ yang tidak bisa dibuka.
            logger.exception("Gagal menyimpan hasil asesmen ke sesi")

        payload["run_id"] = str(run_id)
        payload["redirect_url"] = f"/result/{run_id}/"
        return Response(payload, status=status.HTTP_200_OK)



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
    """GET /api/v1/analysis/results/public/<uuid>/ - hasil asesmen dari sesi (tanpa login)."""

    permission_classes = [AllowAny]

    def get(self, request, run_id=None, *args, **kwargs):
        result = request.session.get(f"assessment_result_{run_id}")
        if not result:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        out = dict(result)
        out["run_id"] = str(run_id)
        out["category_label"] = CATEGORY_LABELS.get(
            out.get("category"), out.get("category") or "-"
        )
        return Response(out, status=status.HTTP_200_OK)
