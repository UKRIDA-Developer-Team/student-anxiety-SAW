from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models import Prefetch
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie

from . import dashboard_data as dd
from . import feedback_data as fd
from . import question_data as qd
from .content import FEEDBACK_CATEGORIES, FEEDBACK_RATINGS, SECTIONS

ADMIN_REMEMBER_SECONDS = 30 * 24 * 60 * 60  # "Ingat sesi saya selama 30 hari"

# Dipakai saat section di DB tidak punya opsi aktif.
DEFAULT_OPTIONS = [
    {"value": 1, "label": "Opsi A"},
    {"value": 2, "label": "Opsi B"},
    {"value": 3, "label": "Opsi C"},
    {"value": 4, "label": "Opsi D"},
]


# -----------------------------------------------------------------------
# Halaman publik
# -----------------------------------------------------------------------

def home(request):
    """Landing page. Presentation only: no business logic here."""
    return render(request, "core/home.html")


def _sections_from_db():
    """Bagian asesmen dari DB.

    Mengembalikan ([], 0) bila tabel belum ada (migrasi core belum dijalankan)
    atau database tidak dapat dihubungi, sehingga pemanggil bisa memakai
    fallback content.SECTIONS.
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
        return [], 0

    sections = []
    total_questions = 0
    for sec in section_rows:
        questions = []
        section_options = []
        for question in sec.questions.all():
            options = [
                {"value": opt.value, "label": opt.label} for opt in question.options.all()
            ]
            if options and not section_options:
                section_options = options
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
                "options": section_options or DEFAULT_OPTIONS,
                "questions": questions,
            }
        )
        total_questions += len(questions)

    return sections, total_questions


@ensure_csrf_cookie
def assessment(request):
    """Form asesmen. Dinamis dari DB jika tersedia, fallback ke content.SECTIONS."""
    sections, total_questions = _sections_from_db()
    if not sections:
        sections = SECTIONS
        total_questions = sum(len(s["questions"]) for s in SECTIONS)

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
    return render(request, "core/feedback.html", {
        "categories": FEEDBACK_CATEGORIES,
        "ratings": FEEDBACK_RATINGS,
        "submit_url": getattr(settings, "FEEDBACK_SUBMIT_URL", ""),
    })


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
def admin_questions(request):
    """Manajemen pertanyaan. Dinamis dari DB jika tersedia."""
    from apps.core.models import Question

    try:
        questions_qs = list(
            Question.objects.select_related("section")
            .prefetch_related("options")
            .order_by("section__order", "order", "id")
        )
    except DatabaseError:
        # Migrasi core belum dijalankan: pakai data contoh.
        questions_qs = []

    if questions_qs:
        questions = []
        for q in questions_qs:
            options = [
                {"kode": opt.code, "label": opt.label, "bobot": opt.value, "teks": f"{opt.code}: {opt.label} ({opt.value})"}
                for opt in q.options.all()
            ]
            questions.append(
                {
                    "id": q.code,
                    "no": q.order or 0,
                    "section": q.section.title if q.section else "",
                    "judul": q.section.title if q.section else "",
                    "teks": q.text,
                    "catatan": q.hint,
                    "opsi": options,
                    "aktif": q.is_active,
                    "tanggal": q.updated_at.strftime("%d %b %Y") if q.updated_at else "",
                    "jam": q.updated_at.strftime("%H:%M WIB") if q.updated_at else "",
                    "tipe": q.question_type,
                }
            )
        total_aktif = sum(1 for qq in questions if qq["aktif"])
        section_options = qd.get_section_options(questions) if questions else []
    else:
        questions = qd.get_questions()
        total_aktif = qd.count_active(questions)
        section_options = qd.get_section_options(questions)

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
            "question_submit_url": getattr(settings, "QUESTION_SUBMIT_URL", ""),
        },
    )


@user_passes_test(_is_admin, login_url="core:admin_login")
def admin_feedback(request):
    """Review feedback pengguna. Filter dan paginasi dilakukan di data layer."""
    q = request.GET.get("q", "").strip()
    kategori = request.GET.get("kategori", "")
    kepuasan = request.GET.get("kepuasan", "")

    items = fd.get_feedback(q=q, kategori=kategori, kepuasan=kepuasan)
    page_obj = Paginator(items, fd.PAGE_SIZE).get_page(request.GET.get("page"))

    # Query string untuk link paginasi, tanpa parameter page
    filter_params = {k: v for k, v in {"q": q, "kategori": kategori, "kepuasan": kepuasan}.items() if v}
    filter_qs = f"&{urlencode(filter_params)}" if filter_params else ""

    return render(request, "core/admin_feedback.html", {
        "today_label": dd.format_tanggal_id(timezone.localdate()),
        "total_masuk": fd.total_masuk(),
        "indeks_kepuasan": fd.indeks_kepuasan(),
        "q": q,
        "kategori": kategori,
        "kepuasan": kepuasan,
        "kategori_options": fd.KATEGORI_OPTIONS,
        "kepuasan_options": fd.KEPUASAN_OPTIONS,
        "page_obj": page_obj,
        "page_window": dd.page_window(page_obj.number, page_obj.paginator.num_pages),
        "total_hasil": len(items),
        "filter_qs": filter_qs,
    })