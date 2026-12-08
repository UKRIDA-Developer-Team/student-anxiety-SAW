"""
Rule-based recommendations for Opsi B.

Alternatives come from the per-criterion recommendation map: each alternative
is scored by the strongest (max) of its answered criteria. Missing criteria are
absent from the normalized input, so a recommendation is never built from a
question the student did not answer.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# Action groups land in the same buckets as the notebook's ALTERNATIVE_MAP.
# ``stress_level`` is a normal risk factor and sits under Konseling.
ALTERNATIVE_MAP = {
    "Belajar": ["study_hours", "academic_performance"],
    "Tidur": ["sleep_hours"],
    "Olahraga": ["physical_activity"],
    "Konseling": ["anxiety_score", "burnout_score", "stress_level"],
    "Rekreasi": ["financial_stress", "family_expectation"],
}

ALTERNATIVE_TEXTS = {
    "Belajar": (
        "Atur ulang jadwal belajar: batasi sesi yang terlalu panjang, beri jeda "
        "singkat setiap 45 sampai 60 menit, dan susun prioritas tugas per hari. "
        "Jika nilai menurun, pertimbangkan bimbingan dari dosen wali atau "
        "belajar bersama teman."
    ),
    "Tidur": (
        "Perbaiki pola tidur: usahakan tidur 7 sampai 9 jam dengan jam tidur dan "
        "jam bangun yang konsisten, dan kurangi penggunaan gawai sebelum tidur."
    ),
    "Olahraga": (
        "Tingkatkan aktivitas fisik: mulai dari olahraga ringan 20 sampai 30 "
        "menit, misalnya jalan cepat, sebanyak 3 sampai 4 kali seminggu."
    ),
    "Konseling": (
        "Pertimbangkan berbicara dengan konselor kampus atau tenaga profesional "
        "untuk membantu mengelola kecemasan, kelelahan, dan stres yang Anda "
        "rasakan."
    ),
    "Rekreasi": (
        "Sediakan waktu untuk kegiatan yang menyenangkan dan menenangkan. Jika "
        "tekanan berasal dari kondisi keuangan atau harapan keluarga, bicarakan "
        "dengan orang yang dipercaya, bimbingan kampus, atau layanan beasiswa "
        "dan bantuan biaya."
    ),
}

CATEGORY_TEXTS = {
    "RISIKO_TINGGI": (
        "Tingkat risiko kecemasan Anda tergolong tinggi. Disarankan "
        "berkonsultasi dengan konselor kampus atau tenaga profesional."
    ),
    "RISIKO_SEDANG": (
        "Tingkat risiko kecemasan Anda tergolong sedang. Perhatikan faktor yang "
        "disarankan di bawah ini dan pantau kondisi Anda secara berkala."
    ),
    "RISIKO_RENDAH": "Tingkat risiko kecemasan Anda tergolong rendah.",
}

MAINTAIN_TEXT = (
    "Kondisi Anda saat ini berada dalam batas yang baik. Pertahankan pola "
    "tidur, belajar, dan aktivitas yang sudah berjalan, dan lakukan skrining "
    "ulang secara berkala."
)

SOFT_PREFIX = (
    "Tidak ada satu faktor yang menonjol, tetapi beberapa faktor berada pada "
    "tingkat sedang. Mulailah dari langkah berikut, dan lakukan skrining ulang "
    "dalam 2 sampai 4 minggu."
)

DISCLAIMER_TEXT = "Hasil ini merupakan skrining awal, bukan diagnosis klinis."

# Label singkat kategori, dipakai untuk menampilkan hasil (bukan logika
# keputusan). Label lama dipertahankan agar hasil tersimpan tetap terbaca.
CATEGORY_LABELS = {
    "RISIKO_TINGGI": "Risiko tinggi",
    "RISIKO_SEDANG": "Risiko sedang",
    "RISIKO_RENDAH": "Risiko rendah",
    "TINDAK_LANJUT_SEGERA": "Tindak lanjut segera",
    "ASESMEN_LANJUTAN": "Asesmen lanjutan",
    "PENCEGAHAN_AKTIF": "Pencegahan aktif",
    "PANTAU_BERKALA": "Pantau berkala",
    "PANTAU_RUTIN": "Pantau rutin",
}


def _clean_norm(norm: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """Keep numeric criterion values only; missing criteria stay absent."""
    cleaned = {}
    for key, value in (norm or {}).items():
        if isinstance(value, bool):
            continue
        try:
            cleaned[str(key)] = float(value)
        except (TypeError, ValueError):
            continue
    return cleaned


def select_alternatives(
    norm: Dict[str, float],
    v_level: str,
    threshold: float = 0.6,
    max_items: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Score every alternative by the max of its answered criteria.

    Returns the selected alternatives (descending score), every alternative
    score, the dominant criterion and whether the "nothing passed" fallback
    applies. When V is medium/high but nothing reaches the threshold, the
    top-ranked alternative is returned with ``soft=True`` so the advice does
    not contradict the category.
    """
    values = _clean_norm(norm)

    scored: List[Dict[str, Any]] = []
    for alternative, criteria in ALTERNATIVE_MAP.items():
        answered = [(name, values[name]) for name in criteria if name in values]
        if not answered:
            continue
        criterion, score = max(answered, key=lambda item: item[1])
        scored.append(
            {
                "alternative": alternative,
                "score": score,
                "criterion": criterion,
            }
        )

    # Stable sort: equal scores keep the ALTERNATIVE_MAP order.
    scored.sort(key=lambda item: item["score"], reverse=True)

    picked = [
        {**item, "soft": False}
        for item in scored
        if item["score"] >= threshold
    ]
    if max_items is not None:
        picked = picked[:max_items]

    fallback = False
    if not picked:
        if v_level in ("medium", "high") and scored:
            picked = [{**scored[0], "soft": True}]
        else:
            fallback = True

    dominant = None
    if values:
        criterion, score = max(values.items(), key=lambda item: item[1])
        dominant = {"criterion": criterion, "score": score}

    return {
        "selected": picked,
        "scores": {item["alternative"]: item["score"] for item in scored},
        "dominant": dominant,
        "fallback": fallback,
        "threshold": threshold,
    }


def _recommendation(
    rec_type: str,
    priority: int,
    text: str,
    *,
    key: str = None,
    **extra: Any,
) -> Dict[str, Any]:
    recommendation = {
        "type": rec_type,
        "priority": priority,
        "text": text,
        "for_student": True,
        "for_teacher": True,
    }
    if key is not None:
        recommendation["key"] = key
    recommendation.update(extra)
    return recommendation


def build_recommendations(
    category: str,
    v_level: str = None,
    selection: Optional[Dict[str, Any]] = None,
    for_student: bool = True,
) -> List[Dict[str, Any]]:
    """
    Build the ordered recommendation list: one category text (priority 1),
    selected alternative texts (priority 2 and up), then the disclaimer (99).

    A high-risk category always carries a counseling pointer, even when the
    map selected other alternatives.
    """
    selection = selection or {}
    selected = list(selection.get("selected") or [])
    recommendations: List[Dict[str, Any]] = []

    if category in CATEGORY_TEXTS:
        recommendations.append(
            _recommendation(
                "category", 1, CATEGORY_TEXTS[category], key=category
            )
        )

    for index, item in enumerate(selected):
        alternative = item.get("alternative")
        text = ALTERNATIVE_TEXTS.get(alternative)
        if not text:
            continue
        if item.get("soft") and index == 0:
            text = f"{SOFT_PREFIX} {text}"
        recommendations.append(
            _recommendation(
                "alternative",
                2 + index,
                text,
                key=alternative,
                alternative=alternative,
                score=item.get("score"),
                criterion=item.get("criterion"),
                soft=bool(item.get("soft")),
            )
        )

    if not selected:
        recommendations.append(
            _recommendation("maintain", 2, MAINTAIN_TEXT, key="Pertahankan")
        )

    selected_names = {item.get("alternative") for item in selected}
    if category == "RISIKO_TINGGI" and "Konseling" not in selected_names:
        recommendations.append(
            _recommendation(
                "alternative",
                max(2, 2 + len(selected)),
                ALTERNATIVE_TEXTS["Konseling"],
                key="Konseling",
                alternative="Konseling",
                reason="high_category",
            )
        )

    recommendations.append(
        _recommendation("disclaimer", 99, DISCLAIMER_TEXT)
    )

    if not for_student:
        for recommendation in recommendations:
            recommendation["for_student"] = False

    return recommendations
