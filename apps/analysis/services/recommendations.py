"""
Rule-based recommendations for Opsi B.
"""
from __future__ import annotations

from typing import Any, Dict, List


RECOMMENDATION_RULES = {
    "categories": {
        "TINDAK_LANJUT_SEGERA": "Segera berkonsultasi dengan guru BK atau psikolog sekolah",
        "ASESMEN_LANJUTAN": "Gejala menonjol meski faktor terukur tidak tinggi, bicarakan dengan guru BK untuk menggali penyebab lain",
        "PENCEGAHAN_AKTIF": "Perbaiki faktor dominan sekarang, isi ulang skrining dalam 2 sampai 4 minggu",
        "PANTAU_BERKALA": "Perhatikan faktor sedang, isi ulang skrining dalam 1 sampai 2 bulan",
        "PANTAU_RUTIN": "Pertahankan kebiasaan, isi ulang skrining berkala",
    },
    "factors": {
        "sleep_hours": "Tidur 7 sampai 9 jam dengan jadwal teratur",
        "physical_activity": "Aktivitas fisik ringan 20 sampai 30 menit, beberapa kali seminggu",
        "study_hours": "Pecah belajar menjadi sesi pendek dengan jeda",
        "academic_performance": "Cari dukungan belajar dari guru mata pelajaran atau guru BK",
        "burnout_score": "Atur ulang beban tugas dan bicarakan kelelahan dengan guru BK",
        "financial_stress": "Tanyakan beasiswa atau bantuan biaya ke sekolah",
        "family_expectation": "Komunikasikan beban dan harapan, guru BK dapat menjembatani",
    }
}

SAFETY_MESSAGE = "Segera hubungi guru BK atau tenaga kependidikan yang bertugas. Jika ada pikiran untuk menyakiti diri sendiri atau orang lain, segera cari bantuan darurat."

# Label singkat kategori, dipakai untuk menampilkan hasil (bukan logika keputusan).
CATEGORY_LABELS = {
    "TINDAK_LANJUT_SEGERA": "Tindak lanjut segera",
    "ASESMEN_LANJUTAN": "Asesmen lanjutan",
    "PENCEGAHAN_AKTIF": "Pencegahan aktif",
    "PANTAU_BERKALA": "Pantau berkala",
    "PANTAU_RUTIN": "Pantau rutin",
}


def build_recommendations(
    category: str,
    dominant_factors: List[Dict[str, Any]] = None,
    has_cluster: bool = False,
    override_reason: str = None,
    for_student: bool = True,
) -> List[Dict[str, Any]]:
    recommendations = []
    
    # Safety message for O1 (always added, cannot be disabled)
    if override_reason == "O1":
        recommendations.append({
            "type": "safety",
            "priority": 0,
            "text": SAFETY_MESSAGE,
            "for_student": True,
            "for_teacher": True,
        })
    
    # Category recommendation
    if category in RECOMMENDATION_RULES["categories"]:
        recommendations.append({
            "type": "category",
            "priority": 1,
            "key": category,
            "text": RECOMMENDATION_RULES["categories"][category],
            "for_student": True,
            "for_teacher": True,
        })
    
    # Dominant factor recommendations (max 3)
    if dominant_factors:
        for i, df in enumerate(dominant_factors[:3]):
            factor_key = df.get("factor")
            if factor_key in RECOMMENDATION_RULES["factors"]:
                recommendations.append({
                    "type": "factor",
                    "priority": 2 + i,
                    "key": factor_key,
                    "text": RECOMMENDATION_RULES["factors"][factor_key],
                    "contribution": df.get("contribution"),
                    "r": df.get("r"),
                    "for_student": True,
                    "for_teacher": True,
                })
    
    # Limit to 5 suggestions for students
    if for_student:
        # Keep all for internal, but mark limit
        pass
    
    # Add disclaimer
    recommendations.append({
        "type": "disclaimer",
        "priority": 99,
        "text": "Hasil ini adalah skrining awal, bukan diagnosis klinis.",
        "for_student": True,
        "for_teacher": True,
    })
    
    return recommendations
