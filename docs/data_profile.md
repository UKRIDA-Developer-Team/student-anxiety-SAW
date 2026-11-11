# Data Profile

Tanggal: 2026-10-28

## Sumber data yang ada
- Fixtures: `apps/analysis/fixtures/initial_criteria.json`
- Models: `Project`, `Criterion`, etc. - struktur fleksibel, admin-editable

## Pertanyaan untuk pemilik proyek (dari rencana)
Perlu dikonfirmasi:
1. Skala aktual tiap kolom, terutama `anxiety_score` (0-21 atau 1-10) dan satuan `physical_activity` (jam/minggu atau menit/hari?)
2. Apakah kolom `self_harm_flag` sudah ada atau perlu ditambah di form
3. Bobot pakar final hasil AHP bersama guru BK (saat ini ada usulan sementara)
4. Apakah ada label penilaian guru BK untuk validasi tambahan
5. Rumus normalisasi pada SAW yang ada, jika berbeda dari rentang tetap - **sudah teridentifikasi**: benefit pakai `x/max(x)`, cost pakai `(max-x)/(max-min)`. Akan diubah ke rentang tetap.

## Asumsi awal (untuk mulai implementasi)
Berdasarkan rencana dan pola umum:
- 7 faktor risiko SAW: study_hours (alias lama: study_hours_per_day), academic_performance, sleep_hours, physical_activity, burnout_score, financial_stress, family_expectation
- 3 gejala (keluar dari SAW): anxiety_score (skala 0-21 GAD-7 style?), burnout_score (0-10), stress_level (1-10)
- Arah: study_hours (benefit - lebih banyak jam belajar bisa berkorelasi positif?), academic_performance (cost - nilai tinggi bisa jadi beban? atau benefit? rencana bilang: study_hours benefit, academic_performance cost, sleep_hours cost, physical_activity cost, financial_stress benefit, family_expectation benefit - perlu dicocokkan dengan teori)
- self_harm_flag - boolean/flag untuk override O1

Akan dicek fixtures dan data yang ada untuk konfirmasi.
