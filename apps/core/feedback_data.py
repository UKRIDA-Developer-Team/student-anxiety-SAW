"""Sumber data halaman Review Feedback Pengguna.

STUB: lima contoh dari Figma diulang menjadi 428 entri agar filter dan
paginasi bisa diuji. Ganti get_feedback(), total_masuk(), dan
indeks_kepuasan() dengan query model/API setelah disepakati (lihat CONTRACT.md).
"""
from datetime import datetime

PAGE_SIZE = 5
TOTAL_STUB = 428
INDEKS_KEPUASAN_STUB = 4.8  # STUB: belum dihitung dari seluruh data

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

# STUB: lima contoh dari Figma.
_BASE = [
    {
        "nama": "Budu Santoso", "email": "budu.santoso@email.com",
        "kategori": "pengalaman", "kepuasan": "ideal", "status": None,
        "waktu": datetime(2024, 10, 24, 10, 15),
        "pesan": "Interface sangat nyaman di mata, warna hijaunya menenangkan sebelum tidur. "
                 "Hasil evaluasi PSQI sangat akurat dengan apa yang saya rasakan seminggu terakhir.",
    },
    {
        "nama": None, "email": None,
        "kategori": "akurasi", "kepuasan": "puas", "status": None,
        "waktu": datetime(2024, 10, 24, 8, 30),
        "pesan": "Rekomendasi higiene tidurnya sangat praktis. Mungkin bisa ditambahkan opsi "
                 "ekspor laporan ke PDF langsung dari halaman hasil asesmen agar bisa dicetak.",
    },
    {
        "nama": "Siti Rahmawati", "email": "siti.rahma@gmail.com",
        "kategori": "saran", "kepuasan": "sangat", "status": None,
        "waktu": datetime(2024, 10, 23, 21, 40),
        "pesan": "Tolong buatkan alarm pengingat jam tidur malam dan tracker jadwal bangun pagi "
                 "terintegrasi kalender HP! Aplikasinya sangat menyejukkan digunakan.",
    },
    {
        "nama": "Hendra Wijaya", "email": "hendra.w@corp.id",
        "kategori": "bug", "kepuasan": None, "status": "tim_teknis",
        "waktu": datetime(2024, 10, 23, 16, 10),
        "pesan": "Saat submit kuesioner dengan koneksi agak lambat sempat loading berputar lama "
                 "di tombol kirim tanpa notifikasi timeout. Mohon perbaikan optimasi jaringan.",
    },
    {
        "nama": "Dian Kusuma", "email": "dian.k@outlook.com",
        "kategori": "pengalaman", "kepuasan": "puas", "status": None,
        "waktu": datetime(2024, 10, 22, 19, 25),
        "pesan": "Kuesionernya simpel dan hanya butuh 1-2 menit sesuai estimasi. Sangat membantu "
                 "mahasiswa yang sering insomnia untuk mengetahui pola istirahat mingguan.",
    },
]


def _to_view(entry):
    """Menyiapkan teks dan gaya tampilan. Template tidak menghitung apa pun."""
    kat = KATEGORI[entry["kategori"]]
    kep = KEPUASAN.get(entry["kepuasan"]) if entry["kepuasan"] else None
    st = STATUS.get(entry["status"]) if entry["status"] else None
    w = entry["waktu"]
    return {
        "id": entry["id"],
        "nama": entry["nama"] or "Responden Anonim",
        "kontak": entry["email"] or "Kontak tidak dicantumkan",
        "anonim": not entry["nama"],
        "kategori": entry["kategori"],
        "kategori_label": kat["label"],
        "kategori_style": kat["style"],
        "kepuasan": entry["kepuasan"] or "",
        "kepuasan_label": kep["label"] if kep else "",
        "kepuasan_style": kep["style"] if kep else "",
        "status_label": st["label"] if st else "",
        "status_style": st["style"] if st else "",
        "waktu": f"{w.day:02d} {BULAN_SINGKAT[w.month - 1]} {w.year}, {w:%H:%M} WIB",
        "pesan": entry["pesan"],
    }


# STUB: urutan mengikuti urutan data. Query asli harus memakai order_by("-waktu").
_ALL = [
    _to_view({**_BASE[i % len(_BASE)], "id": f"fb-{i + 1:03d}"})
    for i in range(TOTAL_STUB)
]


def _feedback_queryset_to_view(qs):
    """Convert Feedback queryset to view dicts compatible with template."""
    items = []
    for entry in qs:
        kat = KATEGORI.get(entry.category)
        kep = KEPUASAN.get(entry.satisfaction) if entry.satisfaction else None
        st = STATUS.get(entry.status) if entry.status else None
        w = entry.created_at
        items.append({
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
        })
    return items


def get_feedback(q="", kategori="", kepuasan=""):
    try:
        from .models import Feedback
        from django.db.models import Q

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
        if qs.exists():
            return _feedback_queryset_to_view(qs)
    except Exception:
        pass

    items = _ALL
    if kategori in KATEGORI:
        items = [x for x in items if x["kategori"] == kategori]
    if kepuasan in KEPUASAN:
        items = [x for x in items if x["kepuasan"] == kepuasan]
    if q:
        needle = q.lower()
        items = [
            x for x in items
            if needle in x["nama"].lower()
            or needle in x["kontak"].lower()
            or needle in x["pesan"].lower()
        ]
    return items


def total_masuk():
    try:
        from .models import Feedback

        if Feedback.objects.exists():
            return Feedback.objects.count()
    except Exception:
        pass
    return len(_ALL)  # STUB


def indeks_kepuasan():
    try:
        from .models import Feedback
        from django.db.models import Avg

        mapping = {"sangat": 5, "puas": 4, "cukup": 3, "kurang": 2}
        qs = Feedback.objects.exclude(satisfaction__isnull=True).exclude(satisfaction="")
        if qs.exists():
            total = 0
            count = 0
            for f in qs:
                if f.satisfaction in mapping:
                    total += mapping[f.satisfaction]
                    count += 1
            if count:
                return round(total / count, 1)
    except Exception:
        pass
    return INDEKS_KEPUASAN_STUB  # STUB