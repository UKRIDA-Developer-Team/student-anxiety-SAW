from django.conf import settings
from django.shortcuts import render

from .content import FEEDBACK_CATEGORIES, FEEDBACK_RATINGS, SECTIONS


def home(request):
    """Landing page. Presentation only: no business logic here."""
    return render(request, "core/home.html")


def assessment(request):
    """Form asesmen. Struktur diambil dari content.SECTIONS; tidak ada perhitungan skor."""
    return render(request, "core/assessment.html", {
        "sections": SECTIONS,
        "total_questions": sum(len(s["questions"]) for s in SECTIONS),
        # Diisi di settings.py setelah endpoint submit disepakati. Kosong = mode pratinjau.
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
