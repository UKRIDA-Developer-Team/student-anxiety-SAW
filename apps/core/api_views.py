import json
import logging

from django.db import models, transaction
from django.utils.text import slugify
from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analysis import services as saw_services
from apps.analysis.models import FactorSetting
from apps.analysis.services import saw
from apps.core.models import Question, QuestionOption, QuestionSection

logger = logging.getLogger(__name__)


FACTOR_KEYS = set(getattr(saw_services.saw, "RISK_FACTORS", []))
# Burnout is a risk factor now; only anxiety remains a symptom input.
# stress_level was removed entirely.
SYMPTOM_KEYS = {"anxiety"}


def _factor_settings_map():
    """Peta factor_key -> criterion_type. Satu query untuk seluruh permintaan."""
    try:
        return {fs.factor_key: fs.criterion_type for fs in FactorSetting.objects.all()}
    except Exception:
        return {}


def _payload_from_request(request):
    """Baca payload JSON dari request (data DRF atau body mentah)."""
    payload = getattr(request, "data", None)
    if payload is None and hasattr(request, "body"):
        body = request.body
        if isinstance(body, bytes):
            try:
                payload = json.loads(body)
            except Exception:
                payload = {}
        else:
            payload = body
    return payload


class FactorSettingView(APIView):
    permission_classes = [IsAdminUser]

    def patch(self, request, factor_key):
        if factor_key not in saw.RISK_FACTORS:
            return Response({"detail": "Faktor tidak valid."}, status=status.HTTP_404_NOT_FOUND)
        criterion_type = request.data.get("criterion_type") or request.data.get("type")
        if criterion_type not in ("benefit", "cost"):
            return Response({"detail": "Tipe kriteria tidak valid."}, status=status.HTTP_400_BAD_REQUEST)
        fs, _ = FactorSetting.objects.update_or_create(
            factor_key=factor_key,
            defaults={"criterion_type": criterion_type},
        )
        return Response({"factor_key": fs.factor_key, "criterion_type": fs.criterion_type})



class QuestionListCreateView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        questions = Question.objects.select_related("section").prefetch_related("options").order_by("order", "id")
        factor_settings = _factor_settings_map()
        results = [_question_to_dict(q, factor_settings) for q in questions]
        return Response({"count": len(results), "results": results}, status=status.HTTP_200_OK)

    def post(self, request):
        resp = _create_or_update_question(_payload_from_request(request))
        return resp


class QuestionDetailView(APIView):
    permission_classes = [IsAdminUser]

    def patch(self, request, code):
        try:
            question = Question.objects.get(code=code)
        except Question.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        resp = _create_or_update_question(_payload_from_request(request), question)
        return resp

    def delete(self, request, code):
        try:
            Question.objects.get(code=code).delete()
        except Question.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _question_to_dict(q, factor_settings=None):
    if factor_settings is None:
        factor_settings = _factor_settings_map()
    options = []
    for opt in q.options.all().order_by("order", "id"):
        options.append(
            {
                "kode": opt.code,
                "label": opt.label,
                "bobot": opt.value,
                "teks": opt.label,
            }
        )
    criterion_type = None
    if q.question_type == "factor" and q.factor_key and q.factor_key in FACTOR_KEYS:
        criterion_type = factor_settings.get(q.factor_key)
    return {
        "id": q.code,
        "no": q.order or 0,
        "section": q.section.title,
        "section_code": q.section.code,
        "judul": q.section.title,
        "teks": q.text,
        "catatan": q.hint or "",
        "opsi": options,
        "aktif": q.is_active,
        "tanggal": q.created_at.strftime("%d/%m/%Y") if q.created_at else "",
        "jam": q.created_at.strftime("%H:%M") if q.created_at else "",
        "tipe": q.question_type,
        "faktor": q.factor_key,
        "factor_key": q.factor_key,
        "criterion_type": criterion_type,
    }



def _create_or_update_question(payload, question=None):
    created = question is None
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            payload = {}

    teks = (payload.get("teks") or payload.get("text") or "").strip()
    judul = (payload.get("judul") or "").strip()
    section_code = (payload.get("section_code") or payload.get("section") or "").strip()
    question_type = (payload.get("question_type") or payload.get("tipe") or "factor").strip()
    factor_key = (payload.get("factor_key") or payload.get("faktor") or "").strip().lower()
    catatan = (payload.get("catatan") or payload.get("hint") or "").strip()
    # New questions always active
    if created:
        aktif = True
    else:
        aktif = payload.get("aktif", True)
    if isinstance(aktif, str):
        aktif = aktif.lower() in ["true", "1", "yes", "on"]
    opsi = payload.get("opsi") or payload.get("options") or []
    criterion_type = payload.get("criterion_type")
    if criterion_type is not None and criterion_type not in ("benefit", "cost"):
        errors = {"criterion_type": ["Tipe kriteria tidak valid."]}
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)


    errors = {}

    if not teks:
        errors["teks"] = ["Teks pertanyaan wajib diisi."]

    if question_type not in ["factor", "symptom"]:
        errors["question_type"] = ["Jenis pertanyaan tidak valid."]

    if question_type == "factor":
        if factor_key and factor_key not in FACTOR_KEYS:
            errors["factor_key"] = ["Faktor kunci tidak valid."]
    elif question_type == "symptom":
        if factor_key and factor_key not in SYMPTOM_KEYS and factor_key not in getattr(saw_services.saw, "SYMPTOMS", []):
            errors["factor_key"] = ["Faktor/gejala kunci tidak valid."]

    if not section_code and not judul:
        errors["section_code"] = ["Pilih section atau isi judul section baru."]
        errors["judul"] = ["Pilih section atau isi judul section baru."]

    if not isinstance(opsi, list) or len(opsi) != 4:
        errors["opsi"] = ["Harus terdapat tepat 4 opsi (A-D)."]
    else:
        codes = []
        for opt in opsi:
            c = (opt.get("kode") or opt.get("code") or "").strip().upper()
            codes.append(c)
            label = (opt.get("label") or opt.get("teks") or "").strip()
            if not label:
                errors["opsi"] = ["Label opsi wajib diisi."]
                break
            try:
                bobot = int(opt.get("bobot", opt.get("value", 0)))
            except Exception:
                errors["opsi"] = ["Bobot opsi harus berupa angka."]
                break
            if bobot < 0 or bobot > 4:
                errors["opsi"] = ["Bobot opsi harus antara 0-4."]
                break
        if not errors.get("opsi") and sorted(codes) != ["A", "B", "C", "D"]:
            errors["opsi"] = ["Kode opsi harus A, B, C, D."]

    if errors:
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            if section_code:
                try:
                    section = QuestionSection.objects.get(code=section_code)
                except QuestionSection.DoesNotExist:
                    errors["section_code"] = ["Section tidak ditemukan."]
                    return Response(errors, status=status.HTTP_400_BAD_REQUEST)
            else:
                base_slug = slugify(judul) or "section"
                code_candidate = base_slug
                i = 1
                while QuestionSection.objects.filter(code=code_candidate).exists():
                    i += 1
                    code_candidate = f"{base_slug}-{i}"
                max_order = QuestionSection.objects.aggregate(m=models.Max("order"))["m"] or 0
                section = QuestionSection.objects.create(
                    code=code_candidate,
                    title=judul,
                    description=judul,
                    order=max_order + 1,
                    is_active=True,
                )

            if question is None:
                base_qslug = slugify(teks[:40]) or "q"
                qcode = base_qslug
                j = 1
                while Question.objects.filter(code=qcode).exists():
                    j += 1
                    qcode = f"{base_qslug}-{j}"
                max_qorder = Question.objects.filter(section=section).aggregate(m=models.Max("order"))["m"] or 0
                question = Question.objects.create(
                    section=section,
                    code=qcode,
                    text=teks,
                    hint=catatan,
                    order=max_qorder + 1,
                    is_active=True,
                    factor_key=factor_key,
                    question_type=question_type,
                )
            else:
                question.section = section
                question.text = teks
                question.hint = catatan
                question.is_active = bool(aktif)
                question.factor_key = factor_key
                question.question_type = question_type
                question.save()

            # Handle criterion type if provided
            if criterion_type is not None and question_type == "factor" and factor_key and factor_key in FACTOR_KEYS:
                FactorSetting.objects.update_or_create(
                    factor_key=factor_key,
                    defaults={"criterion_type": criterion_type},
                )


            # Upsert options A-D
            for idx, opt in enumerate(sorted(opsi, key=lambda x: (x.get("kode") or x.get("code") or ""))):
                c = (opt.get("kode") or opt.get("code") or "").strip().upper()
                label = (opt.get("label") or opt.get("teks") or "").strip()
                bobot = int(opt.get("bobot", opt.get("value", 0)))
                QuestionOption.objects.update_or_create(
                    question=question,
                    code=c,
                    defaults={"label": label, "value": bobot, "order": idx},
                )

        result = _question_to_dict(question)
        status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(result, status=status_code)
    except Exception:
        logger.exception("Gagal menyimpan pertanyaan")
        return Response(
            {"detail": "Gagal menyimpan pertanyaan."},
            status=status.HTTP_400_BAD_REQUEST,
        )
