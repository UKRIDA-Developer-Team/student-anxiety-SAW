# Data Profile

Tanggal audit: 2026-10-28
Status terakhir: 2026-12-08 — profil di bawah mencerminkan implementasi saat ini.

## Sumber data

- `raw_data/dataset_example.csv` — contoh dataset untuk training.
- `raw_data/dataSmartCare_Cleaned.csv` — dataset bersih yang dipakai untuk
  pelatihan bobot.
- `apps/analysis/fixtures/` — fixture awal untuk criteria/recommendation.
- Upload CSV lewat `/portal/admin/data-mining/` disimpan sebagai
  `MiningDataset` beserta profile dan preview.

## Kolom yang dibutuhkan mining

Target regresi: `anxiety_score` (numerik).

Faktor risiko (7):

| Kolom | Rentang valid | Arah teori |
| --- | --- | --- |
| `study_hours` | 0–12 | benefit |
| `academic_performance` | 0–100 | cost |
| `sleep_hours` | 0–12 | cost |
| `physical_activity` | 0–7 | cost |
| `burnout_score` | 0–10 | benefit |
| `financial_stress` | 1–5 | benefit |
| `family_expectation` | 1–5 | benefit |

Gejala (bukan bobot SAW; dipakai untuk rekomendasi):

| Kolom | Rentang normalisasi |
| --- | --- |
| `anxiety_score` | 0–21 |

`burnout_score` adalah faktor risiko SAW. `anxiety_score` tetap menjadi target
mining dan input peta rekomendasi. `stress_level` dihapus dan tidak dipakai.

## Alias dan validasi

- Nama lama `study_hours_per_day` diterima dan dipetakan ke `study_hours`;
  peringatan `LEGACY_COLUMN_ALIAS` dicatat di profile.
- Kolom hilang dilaporkan sebagai `MISSING_COLUMNS`, target hilang sebagai
  `MISSING_TARGET`; nilai di luar rentang dihitung di `out_of_range`.
- Baris dengan lebih dari 2 faktor hilang dikeluarkan sebelum training; sisa
  nilai kosong diimputasi median.
- Training menolak dataset tanpa `anxiety_score` atau tanpa kolom faktor yang
  dibutuhkan, dengan pesan 400 yang menyebut kolom yang hilang.

## Catatan yang masih perlu konfirmasi pemilik proyek

- Bobot pakar final hasil AHP bersama guru BK (saat ini memakai bobot sementara
  di `services/parameters.py`).
- Apakah ada label penilaian guru BK untuk validasi tambahan.
- Apakah `self_harm_flag` tersedia di semua formulir; bila tidak ada, override
  O1 dilewati.
