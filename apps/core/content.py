"""
Definisi form asesmen (placeholder).

Per CONTRACT §6, kriteria, bobot, dan isi pertanyaan belum final, jadi semuanya
berupa konfigurasi di sini, bukan logika. Ganti isinya tanpa menyentuh template/JS.
`value` hanya kode pilihan yang dikirim apa adanya; frontend tidak menghitung skor.
"""

OPTIONS = [
    {"value": 1, "label": "Opsi A (placeholder)"},
    {"value": 2, "label": "Opsi B (placeholder)"},
    {"value": 3, "label": "Opsi C (placeholder)"},
    {"value": 4, "label": "Opsi D (placeholder)"},
]

SECTIONS = [
    {
        "code": "section_1",
        "title": "Section Card 1 (placeholder)",
        "description": "Deskripsi singkat bagian pertama.",
        "options": OPTIONS,
        "questions": [
            {"code": "q1", "text": "Pertanyaan placeholder 1", "hint": "Petunjuk pengisian (opsional)."},
            {"code": "q2", "text": "Pertanyaan placeholder 2", "hint": ""},
            {"code": "q3", "text": "Pertanyaan placeholder 3", "hint": ""},
        ],
    },
    {
        "code": "section_2",
        "title": "Section Card 2 (placeholder)",
        "description": "Deskripsi singkat bagian kedua.",
        "options": OPTIONS,
        "questions": [
            {"code": "q4", "text": "Pertanyaan placeholder 4", "hint": ""},
            {"code": "q5", "text": "Pertanyaan placeholder 5", "hint": ""},
        ],
    },
]

FEEDBACK_CATEGORIES = [
    {"value": "pengalaman", "label": "Pengalaman Penggunaan"},
    {"value": "hasil", "label": "Kejelasan Hasil"},
    {"value": "fitur", "label": "Saran Fitur Baru"},
    {"value": "bug", "label": "Kendala Teknis / Bug"},
]

FEEDBACK_RATINGS = [
    {"value": "sangat_puas", "label": "Sangat Puas & Terbantu"},
    {"value": "puas", "label": "Puas & Informatif"},
    {"value": "cukup", "label": "Cukup Baik"},
    {"value": "perlu_peningkatan", "label": "Perlu Peningkatan"},
]
