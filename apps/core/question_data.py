"""Sumber data halaman Manajemen Pertanyaan.

STUB: isi contoh sesuai desain Figma. Bobot 0-3 per opsi adalah konfigurasi,
bukan logika tetap (lihat CONTRACT.md §6). Ganti get_questions() dengan query
model/API setelah disepakati.
"""

PAGE_SIZE = 5


def _opsi(items):
    """items: list of (kode, label, bobot). Menyiapkan teks tampilan di sini, bukan di template."""
    return [
        {"kode": k, "label": l, "bobot": b, "teks": f"{k}: {l} ({b})"}
        for k, l, b in items
    ]


# STUB: data contoh dari Figma.
_QUESTIONS_STUB = [
    {
        "id": "q01", "no": 1, "section": "Section 01", "judul": "Durasi Tidur",
        "teks": "Berapa rata-rata durasi tidur Anda setiap malam?",
        "catatan": "Dihitung saat benar-benar terlelap hingga pagi.",
        "opsi": _opsi([("A", "< 5 jam", 3), ("B", "5-6 jam", 2), ("C", "7-8 jam", 0), ("D", "> 9 jam", 1)]),
        "aktif": True, "tanggal": "26 Okt 2026", "jam": "09:30 WIB",
    },
    {
        "id": "q02", "no": 2, "section": "Section 02", "judul": "Latensi Tidur",
        "teks": "Berapa lama waktu yang Anda butuhkan untuk mulai tidur?",
        "catatan": "Indikator latensi permulaan tidur (Sleep Onset Latency).",
        "opsi": _opsi([("A", "< 15 menit", 0), ("B", "15-30 mnt", 1), ("C", "30-60 mnt", 2), ("D", "> 1 jam", 3)]),
        "aktif": True, "tanggal": "25 Okt 2026", "jam": "16:15 WIB",
    },
    {
        "id": "q03", "no": 3, "section": "Section 03", "judul": "Gangguan Tidur",
        "teks": "Seberapa sering Anda terbangun di tengah malam?",
        "catatan": "Termasuk ke kamar kecil, mimpi buruk, atau tanpa sebab.",
        "opsi": _opsi([("A", "Tdk pernah", 0), ("B", "1 kali", 1), ("C", "2-3 kali", 2), ("D", "> 3 kali", 3)]),
        "aktif": True, "tanggal": "24 Okt 2026", "jam": "11:20 WIB",
    },
    {
        "id": "q04", "no": 4, "section": "Section 04", "judul": "Kebugaran Pagi",
        "teks": "Bagaimana perasaan tubuh Anda saat bangun pagi?",
        "catatan": "Kondisi energi fisik dan kejernihan pikiran 30 menit awal bangun.",
        "opsi": _opsi([("A", "Segar bugar", 0), ("B", "Cukup baik", 1), ("C", "Masih lelah", 2), ("D", "Pusing lemas", 3)]),
        "aktif": True, "tanggal": "23 Okt 2026", "jam": "14:45 WIB",
    },
    {
        "id": "q05", "no": 5, "section": "Section 05", "judul": "Higienitas Layar",
        "teks": "Apakah Anda sering menggunakan layar sebelum tidur?",
        "catatan": "Paparan layar menyala menghambat pelepasan melatonin tubuh.",
        "opsi": _opsi([("A", "Tdk pernah", 0), ("B", "Jarang <15m", 1), ("C", "Sering 30-60m", 2), ("D", "Selalu terlelap", 3)]),
        "aktif": True, "tanggal": "22 Okt 2026", "jam": "18:00 WIB",
    },
]


def get_questions():
    # STUB: setiap pertanyaan diberi tipe benefit sebagai contoh.
    # Nilai asli harus berasal dari data/config per kriteria (lihat CONTRACT.md §6).
    return [{"tipe": "benefit", **q} for q in _QUESTIONS_STUB]

def count_active(questions):
    return sum(1 for q in questions if q["aktif"])


def get_section_options(questions):
    """Pilihan section untuk dropdown modal: unik per section, diurutkan berdasarkan nomor."""
    seen = {}
    for q in sorted(questions, key=lambda x: x["no"]):
        seen.setdefault(q["section"], q["no"])
    return [
        {"value": sec, "label": f"{sec} (Urutan {no})"}
        for sec, no in seen.items()
    ]