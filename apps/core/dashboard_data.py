"""Sumber data dashboard admin.

Tabel "Aktivitas Responden Terbaru" dan grafik "Tren Pengisian Kuesioner"
dibaca dari DB (AssessmentResult); kartu statistik masih STUB contoh statis
sesuai desain Figma, diganti pemanggilan service/API nyata setelah endpoint
analitik disepakati (lihat CONTRACT.md). Template dan JavaScript hanya
menampilkan data.
"""
from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

RANGE_OPTIONS = (7, 30, 90)
RECENT_LIMIT = 200
PAGE_SIZE = 5
MAX_SKOR = 21
# STUB: kartu statistik sesuai Figma sampai endpoint analitik (CONTRACT.md) disepakati.
TOTAL_HARI_INI = 142  # STUB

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

# decision_category (lima kategori keputusan SPK) -> kelompok tampilan tabel.
KATEGORI_DARI_KEPUTUSAN = {
    "TINDAK_LANJUT_SEGERA": "kurang_baik",
    "ASESMEN_LANJUTAN": "kurang_baik",
    "PENCEGAHAN_AKTIF": "kualitas_cukup",
    "PANTAU_BERKALA": "sangat_baik",
    "PANTAU_RUTIN": "sangat_baik",
}

# Label faktor risiko SAW untuk popup detail evaluasi.
RISK_FACTOR_LABELS = {
    "study_hours_per_day": "Jam Belajar",
    "academic_performance": "Kinerja Akademik",
    "sleep_hours": "Durasi Tidur",
    "physical_activity": "Aktivitas Fisik",
    "financial_stress": "Tekanan Finansial",
    "family_expectation": "Ekspektasi Keluarga",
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
    # STUB
    return [
        {"label": "Total Pengguna Terdaftar", "value": format_angka_id(1428), "unit": "Jiwa"},
        {"label": "Total Pengisian Form", "value": format_angka_id(3892), "unit": "Sesi SPK"},
        {"label": "Pengisian Hari Ini", "value": format_angka_id(TOTAL_HARI_INI), "unit": "Responden"},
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
        per_hari = (
            AssessmentResult.objects
            .filter(created_at__date__gte=mulai, created_at__date__lte=today)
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


def format_relatif_id(dt):
    detik = int((timezone.now() - dt).total_seconds())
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
    """Skor kecemasan mentah (0-21) dari hasil asesmen; None bila tidak tersedia."""
    symptoms = response.symptoms if isinstance(response.symptoms, dict) else {}
    raw = symptoms.get("anxiety_score")
    if raw is not None:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return None
        return int(value) if value == int(value) else round(value, 1)

    normalized = (response.symptom_scores or {}).get("anxiety")
    try:
        return round(float(normalized) * MAX_SKOR)
    except (TypeError, ValueError):
        return None


def get_recent_responses(klasifikasi=""):
    """Baris 'Aktivitas Responden Terbaru' dari tabel AssessmentResult (DB).

    Kolom per baris mengikuti tabel dashboard: ID (tanpa nama responden),
    waktu pengisian, skor kecemasan, dan kategori. Mengembalikan [] bila
    tabel belum ada, tidak terjangkau, atau kosong — pemanggil menampilkan
    empty state (penyajian data contoh tidak pernah dilakukan).
    """
    from apps.analysis.models import AssessmentResult

    try:
        rows_db = list(
            AssessmentResult.objects.order_by("-created_at")[:RECENT_LIMIT]
        )
    except Exception:
        # DB tidak terjangkau / tabel belum termigrasi: dashboard tidak boleh 500.
        return []

    rows = []
    for r in rows_db:
        keputusan = (r.decision_category or "").strip()
        kategori = KATEGORI_DARI_KEPUTUSAN.get(keputusan, "kualitas_cukup")
        if klasifikasi and kategori != klasifikasi:
            continue
        waktu_local = timezone.localtime(r.created_at)
        skor = _skor_anxiety(r)
        rows.append({
            "id": str(r.pk),
            "resp_id": short_id(r.pk),
            "waktu": format_waktu_id(waktu_local),
            "relatif": format_relatif_id(r.created_at),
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