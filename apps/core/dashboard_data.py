"""Sumber data dashboard admin.

Tabel "Aktivitas Responden Terbaru", grafik "Tren Pengisian Kuesioner", dan
kartu statistik semuanya dibaca dari DB (AssessmentResult / User / Feedback).
Bila tabel belum ada atau DB tidak terjangkau, fungsi mengembalikan nilai
netral — dashboard tetap tampil dengan empty state, bukan 500.
"""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.db import DatabaseError
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.analysis.services.scoring_config import SYMPTOM_SCALES

RANGE_OPTIONS = (7, 30, 90)
RECENT_LIMIT = 200
PAGE_SIZE = 5
MAX_SKOR = int(SYMPTOM_SCALES["anxiety_score"]["max"])

BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
            "Agustus", "September", "Oktober", "November", "Desember"]
BULAN_SINGKAT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul",
                 "Agu", "Sep", "Okt", "Nov", "Des"]
HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

KATEGORI = {
    "sangat_baik": {
        "label": "Sangat Baik",
        "badge": "bg-brand-300 text-brand-900",
        "skor": "bg-brand-100 text-brand-900",
        "avatar": "bg-brand-700 text-white",
    },
    "kualitas_cukup": {
        "label": "Kualitas Cukup",
        "badge": "bg-brand-100 text-brand-900",
        "skor": "bg-brand-100 text-brand-900",
        "avatar": "bg-brand-300 text-brand-900",
    },
    "kurang_baik": {
        "label": "Kurang Baik",
        "badge": "bg-red-100 text-red-700",
        "skor": "bg-red-50 text-red-700",
        "avatar": "bg-red-100 text-red-700",
    },
}
KATEGORI_OPTIONS = [("", "Semua Klasifikasi")] + [(k, v["label"]) for k, v in KATEGORI.items()]

# decision_category -> kelompok tampilan tabel. Kategori baru diturunkan dari
# V; kategori lama tetap dipetakan agar baris lama tidak berubah tampilan.
KATEGORI_DARI_KEPUTUSAN = {
    "RISIKO_TINGGI": "kurang_baik",
    "RISIKO_SEDANG": "kualitas_cukup",
    "RISIKO_RENDAH": "sangat_baik",
    "TINDAK_LANJUT_SEGERA": "kurang_baik",
    "ASESMEN_LANJUTAN": "kurang_baik",
    "PENCEGAHAN_AKTIF": "kualitas_cukup",
    "PANTAU_BERKALA": "sangat_baik",
    "PANTAU_RUTIN": "sangat_baik",
}

# Label faktor risiko SAW untuk popup detail evaluasi.
RISK_FACTOR_LABELS = {
    "study_hours": "Jam Belajar",
    "academic_performance": "Kinerja Akademik",
    "sleep_hours": "Durasi Tidur",
    "physical_activity": "Aktivitas Fisik",
    "burnout_score": "Kelelahan (Burnout)",
    "financial_stress": "Tekanan Finansial",
    "family_expectation": "Ekspektasi Keluarga",
    "stress_level": "Tingkat Stres",
}

def format_tanggal_id(d):
    return f"{HARI_ID[d.weekday()]}, {d.day} {BULAN_ID[d.month - 1]} {d.year}"


def format_angka_id(n):
    return f"{n:,}".replace(",", ".")


def format_desimal_id(nilai):
    """Desimal gaya Indonesia: "1.234,5"; bilangan bulat tanpa desimal ("0")."""
    if nilai == int(nilai):
        return format_angka_id(int(nilai))
    return f"{nilai:,.1f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def get_stat_cards():
    """Kartu statistik dashboard, dihitung dari DB (User, AssessmentResult)."""
    from django.contrib.auth import get_user_model

    from apps.analysis.models import AssessmentResult

    try:
        total_pengguna = get_user_model().objects.count()
        total_sesi = AssessmentResult.objects.count()
        awal_hari = timezone.make_aware(datetime.combine(timezone.localdate(), datetime.min.time()))
        hari_ini = AssessmentResult.objects.filter(created_at__gte=awal_hari).count()
    except Exception:
        # Tabel belum termigrasi / DB tidak terjangkau: tampilkan 0, bukan 500.
        total_pengguna = total_sesi = hari_ini = 0

    return [
        {"label": "Total Pengguna Terdaftar", "value": format_angka_id(total_pengguna), "unit": "Jiwa"},
        {"label": "Total Pengisian Form", "value": format_angka_id(total_sesi), "unit": "Sesi SPK"},
        {"label": "Pengisian Hari Ini", "value": format_angka_id(hari_ini), "unit": "Responden"},
    ]


def get_trend(days, today):
    """Jumlah pengisian kuesioner per hari (zona waktu lokal) dari AssessmentResult.

    Bila DB tidak terjangkau/tabel belum ada, semua nilai 0 — dashboard tetap
    tampil tanpa 500. Ringkasan: rata-rata sesi/hari, puncak, dan hari aktif
    (hari dengan minimal satu pengisian).
    """
    from apps.analysis.models import AssessmentResult

    mulai = today - timedelta(days=days - 1)
    try:
        # Rentang datetime (bukan filter __date) agar query memakai indeks
        # created_at; batas harian dievaluasi di zona waktu lokal.
        batas_bawah = timezone.make_aware(datetime.combine(mulai, datetime.min.time()))
        batas_atas = timezone.make_aware(
            datetime.combine(today + timedelta(days=1), datetime.min.time())
        )
        per_hari = (
            AssessmentResult.objects
            .filter(created_at__gte=batas_bawah, created_at__lt=batas_atas)
            .annotate(hari=TruncDate("created_at"))
            .values("hari")
            .annotate(jumlah=Count("pk"))
        )
        jumlah_per_hari = {row["hari"]: row["jumlah"] for row in per_hari}
    except Exception:
        # DB tidak terjangkau / tabel belum termigrasi: grafik kosong, bukan 500.
        jumlah_per_hari = {}

    labels = [
        (today - timedelta(days=days - 1 - i)).strftime("%d/%m")
        for i in range(days)
    ]
    values = [
        int(jumlah_per_hari.get(today - timedelta(days=days - 1 - i), 0))
        for i in range(days)
    ]

    peak_index = values.index(max(values))
    peak_date = today - timedelta(days=days - 1 - peak_index)
    peak_label = HARI_ID[peak_date.weekday()] if days == 7 else labels[peak_index]
    avg = sum(values) / len(values)
    hari_aktif = sum(1 for v in values if v > 0)

    return {
        "labels": labels,
        "values": values,
        "peak_index": peak_index,
        "summary": {
            "rata_rata": f"{format_desimal_id(round(avg, 1))} sesi",
            "puncak": f"{format_angka_id(values[peak_index])} ({peak_label})",
            "hari_aktif": f"{format_angka_id(hari_aktif)} / {days} hari",
        },
    }


def short_id(uuid_str):
    """Label ID pendek untuk tabel: RESP-XXXXXXXX (UUID penuh disimpan terpisah)."""
    return f"RESP-{str(uuid_str)[:8].upper()}"


def format_waktu_id(dt):
    return f"{dt.day} {BULAN_SINGKAT[dt.month - 1]} {dt.year}, {dt:%H:%M}"


def format_relatif_id(dt, now=None):
    detik = int(((now or timezone.now()) - dt).total_seconds())
    if detik < 60:
        return "baru saja"
    menit = detik // 60
    if menit < 60:
        return f"{menit} menit lalu"
    jam = menit // 60
    if jam < 24:
        return f"{jam} jam lalu"
    return f"{jam // 24} hari lalu"


def _skor_anxiety(response):
    """Skor kecemasan mentah (0-21) dari hasil asesmen; None bila tidak diukur.

    A missing anxiety answer must not be reported as ``0 / 21``.  Only use the
    normalized fallback when the stored result actually contains an anxiety
    component.
    """
    symptoms = response.symptoms if isinstance(response.symptoms, dict) else {}
    raw = symptoms.get("anxiety_score")
    if raw is not None:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return None
        return int(value) if value == int(value) else round(value, 1)

    normalized = (response.symptom_scores or {}).get("anxiety")
    if normalized is None:
        return None
    try:
        return round(float(normalized) * MAX_SKOR)
    except (TypeError, ValueError):
        return None


# Kelompok tampilan tabel -> kategori keputusan SPK (kebalikan KATEGORI_DARI_KEPUTUSAN).
KEPUTUSAN_DARI_KATEGORI = {}
for _keputusan, _kategori in KATEGORI_DARI_KEPUTUSAN.items():
    KEPUTUSAN_DARI_KATEGORI.setdefault(_kategori, []).append(_keputusan)


def get_recent_responses(klasifikasi=""):
    """Baris 'Aktivitas Responden Terbaru' dari tabel AssessmentResult (DB).

    Kolom per baris mengikuti tabel dashboard: ID (tanpa nama responden),
    waktu pengisian, skor kecemasan, dan kategori. Filter klasifikasi
    dievaluasi di DB; mengembalikan [] bila tabel belum ada, tidak
    terjangkau, atau kosong — pemanggil menampilkan empty state.
    """
    from apps.analysis.models import AssessmentResult

    try:
        qs = AssessmentResult.objects.all()
        if klasifikasi:
            keputusan = KEPUTUSAN_DARI_KATEGORI.get(klasifikasi, [])
            if not keputusan:
                return []
            qs = qs.filter(decision_category__in=keputusan)
        rows_db = list(qs.order_by("-created_at")[:RECENT_LIMIT])
    except Exception:
        # DB tidak terjangkau / tabel belum termigrasi: dashboard tidak boleh 500.
        return []

    now = timezone.now()
    rows = []
    for r in rows_db:
        kategori = KATEGORI_DARI_KEPUTUSAN.get((r.decision_category or "").strip(), "kualitas_cukup")
        waktu_local = timezone.localtime(r.created_at)
        skor = _skor_anxiety(r)
        rows.append({
            "id": str(r.pk),
            "resp_id": short_id(r.pk),
            "waktu": format_waktu_id(waktu_local),
            "relatif": format_relatif_id(r.created_at, now=now),
            "skor": skor if skor is not None else "-",
            "kategori": kategori,
            "style": KATEGORI[kategori],
        })
    return rows


def page_window(current, total):
    """Nomor halaman untuk pagination; None berarti '...'."""
    if total <= 7:
        return list(range(1, total + 1))
    keep = sorted({1, total, current - 1, current, current + 1} & set(range(1, total + 1)))
    out, prev = [], 0
    for p in keep:
        if p - prev > 1:
            out.append(None)
        out.append(p)
        prev = p
    return out

def get_section_options(questions):
    """Pilihan section untuk dropdown modal: unik per section, diurutkan berdasarkan nomor."""
    seen = {}
    for q in sorted(questions, key=lambda x: x["no"]):
        seen.setdefault(q["section"], q["no"])
    return [
        {"value": sec, "label": f"{sec} (Urutan {no})"}
        for sec, no in seen.items()
    ]