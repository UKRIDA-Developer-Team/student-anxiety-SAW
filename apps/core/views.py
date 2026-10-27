from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from . import dashboard_data as dd
from . import feedback_data as fd
from . import question_data as qd
from .content import FEEDBACK_CATEGORIES, FEEDBACK_RATINGS, SECTIONS

ADMIN_REMEMBER_SECONDS = 30 * 24 * 60 * 60  # "Ingat sesi saya selama 30 hari"


# -----------------------------------------------------------------------
# Halaman publik
# -----------------------------------------------------------------------

def home(request):
    """Landing page. Presentation only: no business logic here."""
    return render(request, "core/home.html")


def assessment(request):
    """Form asesmen. Struktur diambil dari content.SECTIONS; tidak ada perhitungan skor."""
    return render(request, "core/assessment.html", {
        "sections": SECTIONS,
        "total_questions": sum(len(s["questions"]) for s in SECTIONS),
        "submit_url": getattr(settings, "ASSESSMENT_SUBMIT_URL", ""),
    })


def result(request, run_id=None):
    """Halaman hasil. Data diambil lewat AJAX dari /api/v1/analysis/runs/{id}/results/."""
    ctx = {"run_id": run_id}
    if run_id:
        ctx["run_url"] = f"/api/v1/analysis/runs/{run_id}/"
        ctx["results_url"] = f"/api/v1/analysis/runs/{run_id}/results/"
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
    """Manajemen pertanyaan. Data untuk modal dikirim lewat json_script; penyimpanan menyusul."""
    questions = qd.get_questions()
    page_obj = Paginator(questions, qd.PAGE_SIZE).get_page(request.GET.get("page"))

    return render(request, "core/admin_questions.html", {
        "today_label": dd.format_tanggal_id(timezone.localdate()),
        "page_obj": page_obj,
        "page_window": dd.page_window(page_obj.number, page_obj.paginator.num_pages),
        "total": len(questions),
        "total_aktif": qd.count_active(questions),
        "questions": questions,
        "section_options": qd.get_section_options(questions),
        "question_submit_url": getattr(settings, "QUESTION_SUBMIT_URL", ""),
    })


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