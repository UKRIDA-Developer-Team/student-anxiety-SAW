"""Sumber data dashboard admin.

STUB: semua angka di sini adalah contoh statis sesuai desain Figma.
Ganti isi fungsi-fungsi ini dengan pemanggilan service/API nyata
setelah endpoint analitik disepakati (lihat CONTRACT.md).
Template dan JavaScript hanya menampilkan data yang dikirim view.
"""
from datetime import timedelta

RANGE_OPTIONS = (7, 30, 90)
PAGE_SIZE = 5
MAX_SKOR = 21
TOTAL_HARI_INI = 142  # STUB

BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
            "Agustus", "September", "Oktober", "November", "Desember"]
HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
HARI_SINGKAT = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]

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

# STUB: nilai tren per hari (Sen..Min), sesuai Figma.
TREND_CONTOH = [98, 115, 142, 184, 160, 124, 172]
CONVERSION_RATE = "94,2%"  # STUB

# STUB: contoh responden terbaru.
_RESPONDEN_CONTOH = [
    {"nama": "Dimas Wahyudi", "usia": 24, "waktu": "24 Okt 2024, 09:42", "relatif": "4 menit lalu",
     "skor": 3, "kategori": "sangat_baik"},
    {"nama": "Siti Nurhaliza", "usia": 21, "waktu": "24 Okt 2024, 09:18", "relatif": "28 menit lalu",
     "skor": 8, "kategori": "kualitas_cukup"},
    {"nama": "Bagas Pratama", "usia": 29, "waktu": "24 Okt 2024, 08:55", "relatif": "51 menit lalu",
     "skor": 14, "kategori": "kurang_baik"},
    {"nama": "Anisa Rahmawati", "usia": 26, "waktu": "24 Okt 2024, 08:30", "relatif": "1 jam lalu",
     "skor": 4, "kategori": "sangat_baik"},
    {"nama": "Rizky Perdana", "usia": 32, "waktu": "24 Okt 2024, 07:50", "relatif": "2 jam lalu",
     "skor": 9, "kategori": "kualitas_cukup"},
]


def format_tanggal_id(d):
    return f"{HARI_ID[d.weekday()]}, {d.day} {BULAN_ID[d.month - 1]} {d.year}"


def format_angka_id(n):
    return f"{n:,}".replace(",", ".")


def get_stat_cards():
    # STUB
    return [
        {"label": "Total Pengguna Terdaftar", "value": format_angka_id(1428), "unit": "Jiwa"},
        {"label": "Total Pengisian Form", "value": format_angka_id(3892), "unit": "Sesi SPK"},
        {"label": "Pengisian Hari Ini", "value": format_angka_id(TOTAL_HARI_INI), "unit": "Responden"},
    ]


def get_trend(days, today):
    # STUB: periode 30/90 hari mengulang pola 7 hari.
    if days == 7:
        values = list(TREND_CONTOH)
        labels = [f"{HARI_SINGKAT[i]} ({v})" for i, v in enumerate(values)]
    else:
        values = [TREND_CONTOH[i % len(TREND_CONTOH)] for i in range(days)]
        labels = [(today - timedelta(days=days - 1 - i)).strftime("%d/%m") for i in range(days)]

    peak_index = values.index(max(values))
    peak_label = HARI_ID[peak_index] if days == 7 else labels[peak_index]
    avg = round(sum(values) / len(values))

    return {
        "labels": labels,
        "values": values,
        "peak_index": peak_index,
        "summary": {
            "rata_rata": f"{format_angka_id(avg)} sesi",
            "puncak": f"{format_angka_id(values[peak_index])} ({peak_label})",
            "conversion": CONVERSION_RATE,
        },
    }


def get_recent_responses(klasifikasi=""):
    # STUB: menghasilkan TOTAL_HARI_INI baris dari contoh di atas.
    rows = []
    for i in range(TOTAL_HARI_INI):
        base = _RESPONDEN_CONTOH[i % len(_RESPONDEN_CONTOH)]
        rows.append({
            **base,
            "resp_id": f"RESP-2024-{891 - i:04d}",
            "initials": "".join(p[0] for p in base["nama"].split()[:2]).upper(),
            "style": KATEGORI[base["kategori"]],
            "detail_url": "#",  # TODO: arahkan ke halaman detail responden
        })
    if klasifikasi in KATEGORI:
        rows = [r for r in rows if r["kategori"] == klasifikasi]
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