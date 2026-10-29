"""
Konfigurasi konten halaman publik.

Isi pertanyaan asesmen TIDAK lagi didefinisikan di sini: bank pertanyaan
disimpan di tabel ``core.QuestionSection`` / ``Question`` / ``QuestionOption``
dan dikelola lewat portal admin. Placeholder lama sudah dihapus agar halaman
asesmen tidak pernah menampilkan pertanyaan palsu.
"""

FEEDBACK_CATEGORIES = [
    {"value": "pengalaman", "label": "Pengalaman Penggunaan"},
    {"value": "akurasi", "label": "Akurasi Hasil Asesmen"},
    {"value": "saran", "label": "Saran Fitur Baru"},
    {"value": "bug", "label": "Kendala Teknis / Bug"},
]

FEEDBACK_RATINGS = [
    {"value": "sangat_puas", "label": "Sangat Puas & Terbantu"},
    {"value": "puas", "label": "Puas & Informatif"},
    {"value": "cukup", "label": "Cukup Puas"},
    {"value": "perlu_peningkatan", "label": "Kurang Puas"},
]
