from urllib.parse import urlencode
import json

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models import Max, Prefetch
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.analysis import services as saw_services

from . import dashboard_data as dd
from . import feedback_data as fd
from . import question_data as qd
from .content import FEEDBACK_CATEGORIES, FEEDBACK_RATINGS
from .models import Feedback

ADMIN_REMEMBER_SECONDS = 30 * 24 * 60 * 60  # "Ingat sesi saya selama 30 hari"


# -----------------------------------------------------------------------
# Halaman publik
# -----------------------------------------------------------------------

def home(request):
    """Landing page. Presentation only: no business logic here."""
    return render(request, "core/home.html")


def _sections_from_db():
    """Bagian asesmen dari bank pertanyaan di DB.

    Mengembalikan ``(None, 0)`` bila tabel belum ada (migrasi core belum
    dijalankan) atau database tidak dapat dihubungi, dan ``([], 0)`` bila bank
    pertanyaan kosong. Pemanggil menampilkan empty state pada kedua kasus —
    pertanyaan placeholder tidak pernah dirender sebagai pengganti data DB.
    """
    from apps.core.models import Question, QuestionOption, QuestionSection

    try:
        section_rows = list(
            QuestionSection.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch(
                    "questions",
                    queryset=Question.objects.filter(is_active=True).prefetch_related(
                        Prefetch(
                            "options",
                            queryset=QuestionOption.objects.filter(is_active=True),
                        )
                    ),
                )
            )
            .order_by("order", "id")
        )
    except DatabaseError:
        return None, 0

    sections = []
    total_questions = 0
    for sec in section_rows:
        questions = []
        for question in sec.questions.all():
            options = [
                {"value": opt.value, "label": opt.label} for opt in question.options.all()
            ]
            questions.append(
                {
                    "code": question.code,
                    "text": question.text,
                    "hint": question.hint,
                    "options": options,
                }
            )
        if not questions:
            continue
        sections.append(
            {
                "code": sec.code,
                "title": sec.title,
                "description": sec.description,
                "questions": questions,
            }
        )
        total_questions += len(questions)

    return sections, total_questions


@ensure_csrf_cookie
def assessment(request):
    """Form asesmen. Pertanyaan aktif diambil dari bank pertanyaan di DB."""
    sections, total_questions = _sections_from_db()
    if sections is None:
        # Tabel core belum ada / DB tidak terjangkau: tampilkan empty state agar
        # halaman tidak 500 dan tidak menampilkan pertanyaan placeholder.
        sections = []
        total_questions = 0

    return render(
        request,
        "core/assessment.html",
        {
            "sections": sections,
            "total_questions": total_questions,
            "submit_url": getattr(
                settings, "ASSESSMENT_SUBMIT_URL", "/api/v1/analysis/assess/"
            ),
        },
    )


def result(request, run_id=None):
    """Halaman hasil. Data diambil lewat AJAX dari endpoint hasil publik."""
    ctx = {"run_id": run_id}
    if run_id:
        ctx["results_url"] = f"/api/v1/analysis/results/public/{run_id}/"
    return render(request, "core/result.html", ctx)


def about(request):
    return render(request, "core/about.html")


def feedback(request):
    submit_url = getattr(settings, "FEEDBACK_SUBMIT_URL", "")
    if not submit_url:
        submit_url = "/feedback/submit/"
    return render(request, "core/feedback.html", {
        "categories": FEEDBACK_CATEGORIES,
        "ratings": FEEDBACK_RATINGS,
        "submit_url": submit_url,
    })


@require_http_methods(["POST"])
@ensure_csrf_cookie
def feedback_submit(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail": "Data tidak valid."}, status=400)

    name = (data.get("name") or "").strip() or None
    email = (data.get("email") or "").strip() or None
    category = (data.get("category") or "").strip()
    rating = (data.get("rating") or "").strip() or None
    message = (data.get("message") or "").strip()

    # Map frontend rating values to model values
    rating_map = {
        "sangat_puas": "sangat",
        "puas": "puas",
        "cukup": "cukup",
        "perlu_peningkatan": "kurang",
    }
    satisfaction = rating_map.get(rating, rating)

    valid_categories = {c for c, _ in Feedback.Category.choices}
    valid_satisfaction = {c for c, _ in Feedback.Satisfaction.choices}

    if category not in valid_categories:
        cat_map = {"hasil": "akurasi", "fitur": "saran"}
        category = cat_map.get(category, category)
    if satisfaction not in valid_satisfaction and satisfaction:
        satisfaction = None

    if not category or not message or satisfaction is None:
        return JsonResponse(
            {"detail": "Mohon pilih kategori, tingkat kepuasan, dan tuliskan masukan Anda."},
            status=400,
        )
    if len(message) > 500:
        return JsonResponse({"detail": "Pesan terlalu panjang."}, status=400)

    try:
        Feedback.objects.create(
            name=name,
            email=email,
            category=category,
            satisfaction=satisfaction,
            status=None,
            message=message,
            created_at=timezone.now(),
        )
        return JsonResponse({"detail": "Terima kasih, masukan Anda telah terkirim."}, status=201)
    except Exception:
        return JsonResponse({"detail": "Gagal mengirim. Silakan coba lagi."}, status=500)


# -----------------------------------------------------------------------
# Portal admin
# -----------------------------------------------------------------------

def _authenticate_admin(request, identifier, password):
    """Terima username atau email. Mengembalikan User atau None."""
    if not identifier or not password:
        return None
    username = identifier
    if "@" in identifier:
        match = get_user_model().objects.filter(email__iexact=identifier).first()
        if match:
            username = match.get_username()
    return authenticate(request, username=username, password=password)


def admin_login(request):
    """Login portal admin. Halaman login selalu ditampilkan; hanya autentikasi sesi."""
    dashboard_url = getattr(settings, "ADMIN_DASHBOARD_URL", "/admin/")
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = dashboard_url

    error = None
    identifier = ""
    if request.method == "POST":
        identifier = request.POST.get("identifier", "").strip()
        password = request.POST.get("password", "")
        remember = request.POST.get("remember") == "on"

        user = _authenticate_admin(request, identifier, password)
        if user is None:
            error = "Email/username atau kata sandi salah."
        elif not user.is_staff:
            error = "Akun ini tidak memiliki akses administrator."
        else:
            login(request, user)
            # 0 = sesi berakhir saat browser ditutup
            request.session.set_expiry(ADMIN_REMEMBER_SECONDS if remember else 0)
            return redirect(next_url)

    return render(request, "core/admin_login.html", {
        "error": error,
        "identifier": identifier,
        "next": next_url,
    })


def _is_admin(user):
    return user.is_active and user.is_staff


@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_dashboard(request):
    """Dashboard admin. Hanya menyiapkan data untuk template, tanpa perhitungan SPK."""
    try:
        days = int(request.GET.get("range", dd.RANGE_OPTIONS[0]))
    except ValueError:
        days = dd.RANGE_OPTIONS[0]
    if days not in dd.RANGE_OPTIONS:
        days = dd.RANGE_OPTIONS[0]

    klasifikasi = request.GET.get("klasifikasi", "")
    if klasifikasi not in dd.KATEGORI:
        klasifikasi = ""

    rows = dd.get_recent_responses(klasifikasi)
    page_obj = Paginator(rows, dd.PAGE_SIZE).get_page(request.GET.get("page"))
    today = timezone.localdate()

    # Range dan klasifikasi ikut terbawa di link pagination
    filter_qs = f"&range={days}" + (f"&klasifikasi={klasifikasi}" if klasifikasi else "")

    return render(request, "core/admin_dashboard.html", {
        "today_label": dd.format_tanggal_id(today),
        "stat_cards": dd.get_stat_cards(),
        "ranges": dd.RANGE_OPTIONS,
        "range": days,
        "trend": dd.get_trend(days, today),
        "klasifikasi": klasifikasi,
        "klasifikasi_options": dd.KATEGORI_OPTIONS,
        "filter_qs": filter_qs,
        "page_obj": page_obj,
        "page_window": dd.page_window(page_obj.number, page_obj.paginator.num_pages),
        "max_skor": dd.MAX_SKOR,
    })


@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_response_detail(request, response_id):
    """Populasi popup "Detail Evaluasi" dashboard admin (AJAX, admin only).

    Isi: skor tiap pertanyaan, peringkat faktor SAW (urut kontribusi w×r),
    dan rekomendasi tersimpan. Tidak ada perhitungan SPK di sini.
    """
    from apps.analysis.models import AssessmentResult
    from django.core.exceptions import ObjectDoesNotExist

    try:
        response = AssessmentResult.objects.get(pk=response_id)
    except (AssessmentResult.DoesNotExist, ObjectDoesNotExist, ValueError, DatabaseError):
        return JsonResponse({"detail": "Data respons tidak ditemukan."}, status=404)

    # Label kategori keputusan (bukan logika keputusan) untuk popup.
    from apps.analysis.services.recommendations import CATEGORY_LABELS

    keputusan = (response.decision_category or "").strip()
    kategori = dd.KATEGORI_DARI_KEPUTUSAN.get(keputusan, "kualitas_cukup")
    waktu_local = timezone.localtime(response.created_at)

    return JsonResponse(
        {
            "id": str(response.pk),
            "resp_id": dd.short_id(response.pk),
            "waktu": dd.format_waktu_id(waktu_local),
            "relatif": dd.format_relatif_id(response.created_at),
            "skor": dd._skor_anxiety(response),
            "max_skor": dd.MAX_SKOR,
            "kategori": {
                "kode": kategori,
                "label": dd.KATEGORI[kategori]["label"],
                "badge": dd.KATEGORI[kategori]["badge"],
            },
            "keputusan": {
                "kode": keputusan,
                "label": CATEGORY_LABELS.get(keputusan, keputusan or "-"),
            },
            "V": response.V,
            "S": response.S,
            "override": response.override,
            "override_reason": response.override_reason or "",
            "jawaban": _detail_jawaban(response),
            "peringkat": _detail_peringkat(response),
            "rekomendasi": _detail_rekomendasi(response),
        }
    )


def _detail_jawaban(response):
    """Skor tiap pertanyaan: inputs (kode pertanyaan -> bobot) digabung bank pertanyaan."""
    from apps.core.models import Question

    inputs = response.inputs if isinstance(response.inputs, dict) else {}
    if not inputs:
        return []

    try:
        q_map = {
            q.code: q
            for q in Question.objects.select_related("section")
            .prefetch_related("options")
            .filter(code__in=list(inputs.keys()))
        }
    except DatabaseError:
        q_map = {}

    items = []
    for code, value in inputs.items():
        try:
            value_f = float(value)
        except (TypeError, ValueError):
            value_f = None

        question = q_map.get(str(code))
        jawaban = None
        if question is not None and value_f is not None:
            for opt in question.options.all():
                if float(opt.value) == value_f:
                    jawaban = opt.label
                    break
        if jawaban is None and value_f is not None:
            jawaban = f"Bobot {value_f:g}"

        items.append(
            {
                "sort_section": question.section.order if question else 999,
                "sort_urut": question.order if question else 999,
                "section": question.section.title if question else "",
                "pertanyaan": question.text if question else str(code),
                "tipe": question.question_type if question else "",
                "jawaban": jawaban,
                "bobot": value_f,
            }
        )
    items.sort(key=lambda x: (x.pop("sort_section"), x.pop("sort_urut")))
    return items


def _detail_peringkat(response):
    """Peringkat faktor SAW: urut kontribusi (w × r) menurun, peringkat 1 terbesar."""
    kontribusi = response.factor_contributions if isinstance(response.factor_contributions, dict) else {}
    skor_r = response.factor_scores if isinstance(response.factor_scores, dict) else {}

    def _num(value):
        return value if isinstance(value, (int, float)) else 0

    items = []
    for rank, (key, contribution) in enumerate(
        sorted(kontribusi.items(), key=lambda kv: _num(kv[1]), reverse=True),
        start=1,
    ):
        items.append(
            {
                "peringkat": rank,
                "faktor": dd.RISK_FACTOR_LABELS.get(key, str(key).replace("_", " ").title()),
                "skor": skor_r.get(key),
                "kontribusi": contribution,
                "dominan": any(f.get("factor") == key for f in (response.dominant_factors or [])),
            }
        )
    return items


def _detail_rekomendasi(response):
    """Rekomendasi tersimpan, urut prioritas; hanya menampilkan teks."""
    items = []
    for rec in response.recommendations or []:
        if isinstance(rec, dict):
            items.append({"tipe": rec.get("type") or "", "teks": rec.get("text") or ""})
        else:
            items.append({"tipe": "", "teks": str(rec)})
    return items


@ensure_csrf_cookie
@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_questions(request):
    """Manajemen pertanyaan. Sumber data: bank pertanyaan di DB."""
    from apps.core.models import Question, QuestionSection
    from apps.analysis.models import FactorSetting

    try:
        questions_qs = list(
            Question.objects.select_related("section")
            .prefetch_related("options")
            .order_by("section__order", "order", "id")
        )
        section_options = [
            {"value": s.code, "label": s.title}
            for s in QuestionSection.objects.filter(is_active=True).order_by("order", "id")
        ]
    except DatabaseError:
        # Tabel core belum ada: tampilkan empty state, bukan data contoh.
        questions_qs = []
        section_options = []

    # Get factor settings
    factor_settings = {}
    try:
        for fs in FactorSetting.objects.all():
            factor_settings[fs.factor_key] = fs.criterion_type
    except Exception:
        factor_settings = {}

    questions = []
    for q in questions_qs:
        options = [
            {"kode": opt.code, "label": opt.label, "bobot": opt.value, "teks": opt.label}
            for opt in sorted(q.options.all(), key=lambda x: (x.order, x.id))
        ]
        criterion_type = None
        if q.question_type == "factor" and q.factor_key:
            criterion_type = factor_settings.get(q.factor_key)
        questions.append(
            {
                "id": q.code,
                "no": 0,
                "section": q.section.title if q.section else "",
                "section_code": q.section.code if q.section else "",
                "judul": q.section.title if q.section else "",
                "teks": q.text,
                "catatan": q.hint or "",
                "opsi": options,
                "aktif": q.is_active,
                "tanggal": q.updated_at.strftime("%d %b %Y") if q.updated_at else "",
                "jam": q.updated_at.strftime("%H:%M WIB") if q.updated_at else "",
                "tipe": q.question_type,
                "faktor": q.factor_key or "",
                "factor_key": q.factor_key or "",
                "criterion_type": criterion_type,
            }
        )
    total_aktif = sum(1 for qq in questions if qq["aktif"])
    for idx, item in enumerate(questions, start=1):
        item["no"] = idx

    factor_options = []
    # Add risk factors
    try:
        for fk in getattr(saw_services.saw, "RISK_FACTORS", []):
            label = fk.replace("_", " ").title()
            factor_options.append({"value": fk, "label": label, "group": "factor"})
    except Exception:
        pass
    for sk in ["anxiety", "burnout", "stress"]:
        factor_options.append({"value": sk, "label": sk.replace("_", " ").title(), "group": "symptom"})

    page_obj = Paginator(questions, qd.PAGE_SIZE).get_page(request.GET.get("page"))

    return render(
        request,
        "core/admin_questions.html",
        {
            "today_label": dd.format_tanggal_id(timezone.localdate()),
            "page_obj": page_obj,
            "page_window": dd.page_window(page_obj.number, page_obj.paginator.num_pages),
            "total": len(questions),
            "total_aktif": total_aktif,
            "questions": questions,
            "section_options": section_options,
            "factor_options": factor_options,
            "factor_settings": factor_settings,
            "question_submit_url": getattr(settings, "QUESTION_SUBMIT_URL", "/api/v1/core/questions/"),
        },
    )



@ensure_csrf_cookie
@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_data_mining(request):
    from apps.analysis.models import MiningDataset, ParameterSPK
    from apps.analysis.api_mining import serialize_parameter
    from apps.analysis.services.parameters import EXPERT_WEIGHTS
    from apps.analysis.models import FactorSetting

    datasets = list(MiningDataset.objects.all()[:20])
    dataset_id = request.GET.get("dataset")
    selected_dataset = None
    if dataset_id:
        try:
            selected_dataset = MiningDataset.objects.filter(pk=dataset_id).first()
        except Exception:
            selected_dataset = None
    if not selected_dataset and datasets:
        selected_dataset = datasets[0]

    param_versions = []
    for p in ParameterSPK.objects.all()[:10]:
        try:
            param_versions.append(serialize_parameter(p))
        except Exception:
            param_versions.append({
                "id": str(p.id),
                "version": p.version,
                "is_active": p.is_active,
                "model_name": getattr(p, "model_name", None),
                "is_legacy": (not getattr(p, "model_report", None) or getattr(p, "model_name", None) != "random_forest"),
            })

    param_id = request.GET.get("param")
    selected_param = None
    if param_id:
        try:
            selected_param = ParameterSPK.objects.filter(pk=param_id).first()
        except Exception:
            selected_param = None
    if not selected_param:
        selected_param = ParameterSPK.objects.filter(is_active=True).first()
    if not selected_param:
        selected_param = ParameterSPK.objects.first()
    selected_param_data = serialize_parameter(selected_param) if selected_param else None

    factor_settings = {}
    try:
        for fs in FactorSetting.objects.all():
            factor_settings[fs.factor_key] = fs.criterion_type
    except Exception:
        factor_settings = {}

    expert_weights = {}
    if selected_param_data and selected_param_data.get("weights_expert"):
        expert_weights = selected_param_data.get("weights_expert")
    else:
        expert_weights = dict(EXPERT_WEIGHTS)

    return render(
        request,
        "core/admin_data_mining.html",
        {
            "today_label": dd.format_tanggal_id(timezone.localdate()),
            "datasets": datasets,
            "selected_dataset": selected_dataset,
            "param_versions": param_versions,
            "selected_param": selected_param_data,
            "factor_settings": factor_settings,
            "expert_weights": expert_weights,
            "mining_urls": {
                "upload": "/api/v1/analysis/mining/datasets/",
                "datasets": "/api/v1/analysis/mining/datasets/",
                "train": "/api/v1/analysis/mining/datasets/{id}/train/",
                "param_detail": "/api/v1/analysis/mining/parameters/{id}/",
                "expert_weights": "/api/v1/analysis/mining/parameters/{id}/expert-weights/",
                "activate": "/api/v1/analysis/mining/parameters/{id}/activate/",
            },
            "factor_url_template": "/api/v1/core/factors/",
        },
    )


@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_feedback(request):

    """Review feedback pengguna. Filter dan paginasi dilakukan dari database."""
    from django.db.models import Q

    q = request.GET.get("q", "").strip()
    kategori = request.GET.get("kategori", "")
    kepuasan = request.GET.get("kepuasan", "")

    try:
        if Feedback.objects.exists():
            qs = Feedback.objects.all()
            if kategori in dict(Feedback.Category.choices):
                qs = qs.filter(category=kategori)
            if kepuasan in dict(Feedback.Satisfaction.choices):
                qs = qs.filter(satisfaction=kepuasan)
            if q:
                qs = qs.filter(
                    Q(name__icontains=q)
                    | Q(email__icontains=q)
                    | Q(message__icontains=q)
                )

            total_masuk = Feedback.objects.count()
            items = fd._feedback_queryset_to_view(qs)
            total_hasil = len(items)
            page_obj = Paginator(items, fd.PAGE_SIZE).get_page(request.GET.get("page"))
        else:
            items = fd.get_feedback(q=q, kategori=kategori, kepuasan=kepuasan)
            total_masuk = fd.total_masuk()
            total_hasil = len(items)
            page_obj = Paginator(items, fd.PAGE_SIZE).get_page(request.GET.get("page"))
    except Exception:
        items = fd.get_feedback(q=q, kategori=kategori, kepuasan=kepuasan)
        total_masuk = fd.total_masuk()
        total_hasil = len(items)
        page_obj = Paginator(items, fd.PAGE_SIZE).get_page(request.GET.get("page"))

    filter_params = {k: v for k, v in {"q": q, "kategori": kategori, "kepuasan": kepuasan}.items() if v}
    filter_qs = f"&{urlencode(filter_params)}" if filter_params else ""

    try:
        idx = fd.indeks_kepuasan()
    except Exception:
        idx = fd.indeks_kepuasan()

    return render(request, "core/admin_feedback.html", {
        "today_label": dd.format_tanggal_id(timezone.localdate()),
        "total_masuk": total_masuk,
        "indeks_kepuasan": idx,
        "q": q,
        "kategori": kategori,
        "kepuasan": kepuasan,
        "kategori_options": fd.KATEGORI_OPTIONS,
        "kepuasan_options": fd.KEPUASAN_OPTIONS,
        "page_obj": page_obj,
        "page_window": dd.page_window(page_obj.number, page_obj.paginator.num_pages),
        "total_hasil": total_hasil,
        "filter_qs": filter_qs,
    })