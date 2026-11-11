"""Sumber data halaman Review Feedback Pengguna.

Seluruh data dibaca langsung dari model ``core.Feedback`` (DB). Bila tabel
belum ada / DB tidak terjangkau, fungsi-fungsi di sini mengembalikan nilai
netral — pemanggil menampilkan empty state, bukan data contoh.
"""
from django.db import DatabaseError
from django.db.models import Case, Count, Q, Sum, Value, When
from django.db.models import IntegerField

PAGE_SIZE = 5

BULAN_SINGKAT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
                 "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

KATEGORI = {
    "pengalaman": {"label": "Pengalaman Penggunaan", "style": "bg-brand-100 text-brand-900"},
    "akurasi": {"label": "Akurasi Hasil Asesmen", "style": "bg-brand-100 text-brand-900"},
    "saran": {"label": "Saran Fitur Baru", "style": "bg-brand-100 text-brand-900"},
    "bug": {"label": "Kendala Teknis / Bug", "style": "bg-red-100 text-red-700"},
}

KEPUASAN = {
    "sangat": {"label": "Sangat Puas & Terbantu", "style": "bg-brand-300 text-brand-900"},
    "puas": {"label": "Puas & Informatif", "style": "bg-brand-100 text-brand-900"},
    "cukup": {"label": "Cukup Puas", "style": "bg-brand-100 text-brand-900"},
    "kurang": {"label": "Kurang Puas", "style": "bg-red-50 text-red-700"},
}

STATUS = {
    "tim_teknis": {"label": "Ditangani Tim Teknis", "style": "bg-brand-100 text-brand-900"},
}

KATEGORI_OPTIONS = [("", "Semua Kategori Masukan")] + [(k, v["label"]) for k, v in KATEGORI.items()]
KEPUASAN_OPTIONS = [("", "Semua Tingkat Kepuasan")] + [(k, v["label"]) for k, v in KEPUASAN.items()]

# Bobot numerik untuk indeks kepuasan (dihitung di DB, bukan di Python).
KEPUASAN_SKOR = {"sangat": 5, "puas": 4, "cukup": 3, "kurang": 2}


def feedback_to_view(entry):
    """Konversi satu baris Feedback ke dict tampilan untuk template."""
    kat = KATEGORI.get(entry.category)
    kep = KEPUASAN.get(entry.satisfaction) if entry.satisfaction else None
    st = STATUS.get(entry.status) if entry.status else None
    w = entry.created_at
    return {
        "id": str(entry.pk),
        "nama": entry.name or "Responden Anonim",
        "kontak": entry.email or "Kontak tidak dicantumkan",
        "anonim": not entry.name,
        "kategori": entry.category,
        "kategori_label": kat["label"] if kat else entry.category,
        "kategori_style": kat["style"] if kat else "bg-brand-100 text-brand-900",
        "kepuasan": entry.satisfaction or "",
        "kepuasan_label": kep["label"] if kep else "",
        "kepuasan_style": kep["style"] if kep else "",
        "status_label": st["label"] if st else "",
        "status_style": st["style"] if st else "",
        "waktu": f"{w.day:02d} {BULAN_SINGKAT[w.month - 1]} {w.year}, {w:%H:%M} WIB",
        "pesan": entry.message,
    }


def filter_feedback(q="", kategori="", kepuasan=""):
    """Queryset Feedback dengan filter pencarian/kategori/kepuasan (evaluasi di DB)."""
    from .models import Feedback

    qs = Feedback.objects.all()
    if kategori in KATEGORI:
        qs = qs.filter(category=kategori)
    if kepuasan in KEPUASAN:
        qs = qs.filter(satisfaction=kepuasan)
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(email__icontains=q)
            | Q(message__icontains=q)
        )
    return qs


def total_masuk():
    """Jumlah seluruh feedback; 0 bila tabel belum ada / DB tidak terjangkau."""
    from .models import Feedback

    try:
        return Feedback.objects.count()
    except DatabaseError:
        return 0


def indeks_kepuasan():
    """Indeks kepuasan rata-rata (skala 2-5). Dihitung agregat di DB; None bila kosong."""
    from .models import Feedback

    when_clauses = [
        When(satisfaction=key, then=Value(skor))
        for key, skor in KEPUASAN_SKOR.items()
    ]
    try:
        agg = Feedback.objects.exclude(satisfaction__isnull=True).exclude(satisfaction="").aggregate(
            total=Sum(
                Case(*when_clauses, default=Value(0), output_field=IntegerField())
            ),
            count=Count("pk"),
        )
    except DatabaseError:
        return None
    count = agg["count"] or 0
    if not count:
        return None
    return round((agg["total"] or 0) / count, 1)
