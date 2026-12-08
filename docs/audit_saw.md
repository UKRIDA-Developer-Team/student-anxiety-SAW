# Audit SAW (Existing Codebase)

Tanggal audit: 2026-10-28
Status terakhir: 2026-12-08 — refactor V-only (lihat `CHANGELOG.md`).
Dokumen ini dipertahankan sebagai catatan historis; status implementasi ada di
bagian di bawah.

> **Pembaruan (2026-12-08):** status gejala S, override O1–O3, dan matriks
> V x S sudah dihapus. V memakai **7 faktor risiko**; `stress_level` dihapus
> seluruhnya dan bukan faktor V maupun kriteria rekomendasi. Kategori
> diturunkan dari V saja, dan rekomendasi memakai peta per-kriteria. Bagian
> "Status implementasi (2026-12-03)" di bawah adalah snapshot historis.

## Status implementasi (2026-12-03)
- Normalisasi SAW sudah memakai rentang tetap `(x-min)/(max-min)` /
  `(max-x)/(max-min)` dan di-clip ke `[0,1]`.
- SAW memakai 7 faktor risiko: `study_hours`, `academic_performance`,
  `sleep_hours`, `physical_activity`, `burnout_score`, `financial_stress`,
  `family_expectation`. `burnout_score` juga ikut membentuk status gejala S.
- `ParameterSPK` sudah ada, dengan versi aktif, cache, fallback bobot pakar,
  dan peringatan `NO_ACTIVE_PARAMS` / `INVALID_ACTIVE_PARAMS`.
- Status gejala S, matriks keputusan V x S, override keselamatan O1–O3, faktor
  dominan, dan rekomendasi berbasis aturan sudah diimplementasikan.
- Modul mining (`services/mining.py`) dan command `train_spk` sudah ada.
- Test suite sekarang berjalan lewat `pytest` untuk seluruh app.
- Yang masih terbuka: komparator OLS/Pearson di laporan mining dan beberapa
  test gap; lihat `IMPL_PLAN.md`. Catatan bug jawaban faktor ganda juga masih
  terbuka.

## Temuan Umum
- Arsitektur saat ini: Django + DRF. Modul SAW terpisah di `apps/analysis/services/saw.py` (pure SAW). 
- Model utama: `Project`, `Criterion`, `Alternative`, `AlternativeCriterionValue`, `RecommendationGroup`, `AnalysisRun` (UUID PKs).
- Runner (`apps/analysis/services/runner.py`) memanggil `saw.run_saw_from_dataset()` atau `run_saw_from_alternatives()`, lalu `insights.compute_urgency_levels()` dan `insights.attach_recommendations()`. Hasil disimpan di `AnalysisRun.result`.
- Saat ini sistem mendukung konfigurasi kriteria secara dinamis (admin-editable) - tidak ada skema 9 kolom hardcoded. `Criterion` punya `name`, `type` (benefit/cost), `weight`, `order`. Bobot bisa dijumlahkan bebas (tidak wajib = 1). 
- URL untuk hasil: `saw_dss/urls.py` mount `apps.analysis.api_urls` di `/api/v1/analysis/` dan `apps.analysis.api_urls` juga prefix route dengan `analysis/` sehingga endpoint aktual adalah `/api/v1/analysis/analysis/runs/.../`. Ada gotcha di `core/views.py` yang membuat URL salah, tapi ini masalah di core views - kita tidak boleh merusak existing contract.

## SAW saat ini (`apps/analysis/services/saw.py`)
- `normalize(values, criterion_type)`:
  - benefit: `x / max(x)` (bukan `(x - min)/(max - min)`)
  - cost: `(max(x) - x) / (max(x) - min(x))` 
  - Jika semua sama / denom nol -> return array of 0.0. Jika benefit dan max==0 -> 0.0. Degenerate case handling ada.
- `run_saw()`:
  - Menerima `alternatives` berbentuk `[{"id", "label", "values": {criterion_name: raw_value}}]` dan `criteria` (instances atau dict).
  - Missing value default ke 0.0 (`alt["values"].get(spec["name"], 0.0)`). 
  - `final_score = sum(weighted_values.values())` - bobot digunakan apa adanya (tidak dinormalisasi).
  - Ranking di-sort desc by final_score, rank mulai dari 1.
  - Keluaran sesuai bentuk: `{"ranking": [{"alternative", "label", "final_score", "rank", "normalized_values", "weighted_values"}, ...]}`
- Entry points: `run_saw_from_dataset()` dan `run_saw_from_alternatives()` sama-sama funnel ke `run_saw()`.

## Perbedaan dengan rencana Opsi B
Menurut `IMPLEMENTATION_PLAN.md`, Opsi B mengharuskan:
1. **Hanya 6 faktor risiko yang masuk SAW** - 3 gejala (`anxiety_score`, `burnout_score`, `stress_level`) dikeluarkan dari perhitungan V.
2. **Normalisasi rentang tetap** - benefit `(x - min) / (max - min)`, cost `(max - x) / (max - min)`, di-clip ke [0,1]. Saat ini benefit pakai `x/max` (bukan rentang tetap).
3. **Bobot dibaca dari parameter aktif** di database, harus dijumlahkan = 1. Saat ini bobot hardcoded/configured di Criterion model dan digunakan apa adanya.
4. **Keluaran diperluas**: V, nilai r per faktor, kontribusi, faktor dominan, S, kategori keputusan, override info.
5. **Ada gejala (S)**, matrix keputusan V x S, override keselamatan (O1-O3).
6. **Ada sistem parameter (ParameterSPK) dengan versi aktif** untuk bobot data-mining+pakar.
7. **Rekomendasi berbasis aturan** dari kategori + faktor dominan.

## Yang perlu diubah (minimal, sesuai aturan)
- Normalisasi: ubah menjadi rentang tetap (min-max) dengan clip. Perubahan ini akan mengubah skor lama - perlu dicatat di CHANGELOG.
- Batasi hanya 6 faktor risiko dalam SAW; gejala dipisahkan.
- Tambahkan mekanisme parameter aktif (bisa dengan fallback ke bobot pakar).
- Tambahkan perhitungan status gejala S, matriks keputusan, override, faktor dominan.
- Pertahankan signature publik yang dipakai view/modul lain - tambahkan argumen opsional atau wrapper baru.

## Temuan data/config
- `apps/analysis/fixtures/initial_criteria.json` - sekarang 8 criteria; `stress_level` dihapus pada pembaruan 2026-12-08.
- Belum ada model `ParameterSPK`. Perlu dibuat.
- Belum ada modul `mining/` atau management command `train_spk`.
- Ada tests untuk saw/insights (12 tests di pytest). Tests SAW saat ini menguji formula lama.

## Catatan penting
- Jangan mengubah kontrak API yang ada secara breaking. Tambahkan field baru di output.
- Tetap support cara pemanggilan lama jika memungkinkan.
- Bobot pakar sementara dari rencana: study 0.12, academic 0.12, sleep 0.22, physical 0.12, financial 0.18, family 0.24 (6 faktor). Perlu konfirmasi skala aktual dan mapping nama kolom.
