# Plan: V-only category and per-criterion recommendation map

Repo: UKRIDA-Developer-Team/student-anxiety-SAW (Django, apps/analysis/). Written against commit 9271974. The code is the source of truth. If it differs from this plan, follow the code and report the difference.

> **Catatan eksekusi (2026-12-08):** atas keputusan pengguna, `stress_level`
> dihapus seluruhnya. Implementasi memakai **7 faktor risiko**; `stress_level`
> bukan faktor V dan bukan kriteria rekomendasi. Bagian lain rencana ini tetap
> berlaku.

## Goal

1. Remove the symptom score S, the overrides O1-O3 and the V x S decision matrix.
2. V (the SAW risk index) becomes the only basis for the anxiety category.
3. Recommendations come from a map of per-criterion scores, scored by the strongest criterion (max), not from S, V x S or dominant-factor texts.
4. The map always returns something, including when nothing passes the threshold.
5. Recommendation wording is rewritten in proper Indonesian and the uncovered cases get new texts.
6. stress_level becomes a normal risk factor inside V. It is not a separate symptom.

## Decisions already made (do not re-ask)

- Scope is the Django app only. The notebook is out of scope.
- Category is derived from the V level only: V > 0.60 high, V < 0.35 low, else medium. Keep the existing thresholds.
- Scoring per alternative uses max of its criteria, not mean.
- The self-harm flag and overrides O1-O3 are removed together with S.
- stress_level is a risk factor in V and sits under Konseling in the map.

## Stop and ask the user before these steps

1. **Step 1, stress_level expert weight.** Proposed weights below must be confirmed. Do not invent others.
2. **Step 3, new category labels.** Proposed RISIKO_TINGGI, RISIKO_SEDANG, RISIKO_RENDAH. Confirm, or reuse the old strings.
3. **Step 7, any template or frontend that needs a design choice** (for example what replaces the override banner).

Proposed expert weights (sum 1.00):

| Factor | Direction | Range | Weight |
| --- | --- | --- | --- |
| study_hours | benefit | 0-12 | 0.09 |
| academic_performance | cost | 0-100 | 0.09 |
| sleep_hours | cost | 0-12 | 0.17 |
| physical_activity | cost | 0-7 | 0.09 |
| burnout_score | benefit | 0-10 | 0.12 |
| financial_stress | benefit | 1-5 | 0.14 |
| family_expectation | benefit | 1-5 | 0.20 |
| stress_level | benefit | 1-10 | 0.10 |

anxiety_score stays out of V because it is the mining target. It is still a map criterion (Konseling), normalized 0-21.

## Step 0: baseline

- Check out main and run `pytest apps/analysis`. Record which tests pass before any change.
- Grep for every use of: `SYMPTOMS`, `symptom`, `compute_s`, `s_score`, `S_level`, `override`, `self_harm`, `TINDAK_LANJUT_SEGERA`, `PENCEGAHAN_AKTIF`, `PANTAU_BERKALA`, `PANTAU_RUTIN`, `ASESMEN_LANJUTAN`, `decision matrix`. Include templates, JS and serializers. Keep the list; it drives Steps 3 to 7.
- Do not touch the legacy path (`AnalysisRun`, `runner.py`, `insights.py`) unless the grep shows it imports a removed symbol.

## Step 1: factor configuration (services/saw.py, services/parameters.py)

- Add `stress_level` to `RISK_FACTORS`, `DEFAULT_CRITERION_RANGES` (1-10), the direction table (benefit) and `EXPERT_WEIGHTS` (confirmed values).
- Reduce `SYMPTOMS` so it no longer implies S. Keep `anxiety_score` available as a map input. Remove stress_level and burnout_score from it, since both are now risk factors.
- Fix the `compute_saw_score` docstring (it says 6 factors; it is now 8).
- Check that weights sum to 1 in a test.

Done when: V is computed over 8 factors and a unit test shows a known input gives the expected V.

## Step 2: V in the scoring pipeline (services/scoring.py)

- `assess_student()` computes V only. Remove the S computation and the override checks.
- Keep the normalized per-criterion values (the `r` values) in the result so Step 4 can use them. Include `anxiety_score` normalized to 0-21 and clipped to [0,1].
- A missing answer must not become 0. Pass missing criteria as absent and skip them in the map. The SAW default of 0.0 for missing values is a known issue (cost factors read as maximum risk). Do not fix V's handling here, but the map must never recommend from a criterion the student did not answer.

## Step 3: category from V (services/decision.py)

- Delete S, the overrides, the S level and the matrix.
- Keep one function: `v_level(v)` returning high, medium or low with the existing thresholds.
- Category map (labels pending confirmation): high -> RISIKO_TINGGI, medium -> RISIKO_SEDANG, low -> RISIKO_RENDAH.
- Remove the unused `SEVERITY_ORDER` if nothing else uses it.

## Step 4: recommendation map (new, in services/recommendations.py)

```python
ALTERNATIVE_MAP = {
    "Belajar":   ["study_hours", "academic_performance"],
    "Tidur":     ["sleep_hours"],
    "Olahraga":  ["physical_activity"],
    "Konseling": ["anxiety_score", "burnout_score", "stress_level"],
    "Rekreasi":  ["financial_stress", "family_expectation"],
}
```

Use the repo's key `study_hours` (the notebook calls it `study_hours_per_day`).

Logic for `select_alternatives(norm, v_level, threshold=0.6, max_items=None)`:

1. Score each alternative as the max of its answered criteria. Skip an alternative with no answered criteria.
2. Rank descending. Picked = alternatives with score >= threshold, cut to `max_items`.
3. If nothing is picked:
   - v_level is low: return the fallback text "Pertahankan" (no alternative).
   - v_level is medium or high: return the top-ranked alternative marked as `soft=True`. This case exists because V is a weighted sum, so several mid-range factors can raise V without any single one reaching the threshold. Returning "Pertahankan" there would contradict the category.
4. Return the picked list, all alternative scores, and the dominant criterion (argmax over all answered criteria).

Done when: the unit cases in Step 8 pass.

## Step 5: recommendation wording (services/recommendations.py)

Replace the existing texts. Keep the output structure and priority numbers, and keep the disclaimer at priority 99. Remove the O1 safety message (priority 0) as decided, and remove per-dominant-factor texts and the category texts tied to the old matrix.

Output order: one category text (priority 1), then the selected alternative texts (priority 2 and up), then the disclaimer.

Draft texts (Indonesian). Compare with the existing file and keep any existing wording that is already correct.

| Key | Text |
| --- | --- |
| Belajar | Atur ulang jadwal belajar: batasi sesi yang terlalu panjang, beri jeda singkat setiap 45 sampai 60 menit, dan susun prioritas tugas per hari. Jika nilai menurun, pertimbangkan bimbingan dari dosen wali atau belajar bersama teman. |
| Tidur | Perbaiki pola tidur: usahakan tidur 7 sampai 9 jam dengan jam tidur dan jam bangun yang konsisten, dan kurangi penggunaan gawai sebelum tidur. |
| Olahraga | Tingkatkan aktivitas fisik: mulai dari olahraga ringan 20 sampai 30 menit, misalnya jalan cepat, sebanyak 3 sampai 4 kali seminggu. |
| Konseling | Pertimbangkan berbicara dengan konselor kampus atau tenaga profesional untuk membantu mengelola kecemasan, kelelahan, dan stres yang Anda rasakan. |
| Rekreasi | Sediakan waktu untuk kegiatan yang menyenangkan dan menenangkan. Jika tekanan berasal dari kondisi keuangan atau harapan keluarga, bicarakan dengan orang yang dipercaya, bimbingan kampus, atau layanan beasiswa dan bantuan biaya. |
| Pertahankan (low V, nothing passes) | Kondisi Anda saat ini berada dalam batas yang baik. Pertahankan pola tidur, belajar, dan aktivitas yang sudah berjalan, dan lakukan skrining ulang secara berkala. |
| Soft prefix (medium or high V, nothing passes) | Tidak ada satu faktor yang menonjol, tetapi beberapa faktor berada pada tingkat sedang. Mulailah dari langkah berikut, dan lakukan skrining ulang dalam 2 sampai 4 minggu. Then the top alternative's text. |
| Category RISIKO_TINGGI | Tingkat risiko kecemasan Anda tergolong tinggi. Disarankan berkonsultasi dengan konselor kampus atau tenaga profesional. |
| Category RISIKO_SEDANG | Tingkat risiko kecemasan Anda tergolong sedang. Perhatikan faktor yang disarankan di bawah ini dan pantau kondisi Anda secara berkala. |
| Category RISIKO_RENDAH | Tingkat risiko kecemasan Anda tergolong rendah. |
| Disclaimer | Hasil ini merupakan skrining awal, bukan diagnosis klinis. |

If the category is RISIKO_TINGGI and Konseling was not selected by the map, add the Konseling text anyway. A high category should always carry a counseling pointer.

## Step 6: persistence and migrations (models.py)

- Inspect `AssessmentResult`. For every field tied to S, the override or the old category set (for example `s_score`, `override`, category choices): make it nullable if it is not, stop writing it, and do not drop it. Old rows must stay readable.
- Store the alternative scores and the selected recommendations in the existing JSON field if there is one. Otherwise add a nullable JSON field.
- Create one migration. Run `makemigrations --check` to confirm nothing is left over.

## Step 7: views, serializers, templates, frontend

- `AssessmentResultView`: stop returning S, the S level and override. Return V, V level, category, selected alternatives, alternative scores.
- Update the result page and any JS from the Step 0 grep. Old rows with legacy category strings must still render (fall back to showing the stored string).
- Stop and ask the user what replaces the override banner, if one exists.

## Step 8: mining and parameters

- `train_weights` reads `RISK_FACTORS`, so stress_level flows in. Confirm preprocessing handles a CSV with a `stress_level` column, and check what happens to datasets without it (missing factors are median-imputed; more than 2 missing drops the row, so a dataset lacking the column would lose every row. Make this a clear error, not silent data loss).
- Existing `ParameterSPK` rows hold 7 weights and will fail validation at runtime. Verify the fallback to expert weights with the `INVALID_ACTIVE_PARAMS` warning works and does not crash the assessment.
- Do not auto-retrain. Report that an admin must upload a dataset with stress_level, train and activate.

## Step 9: tests (pytest apps/analysis)

Update `test_saw` and `test_mining` for 8 factors. Add `test_recommendations` with these cases:

| Case | Expected |
| --- | --- |
| One criterion at 1.0, rest 0.0 | That alternative is picked; category follows V |
| anxiety 1.0, burnout 0.0 | Konseling picked (max, not diluted) |
| All criteria below 0.6, V low | Pertahankan |
| All criteria 0.5, V in medium or high | Top alternative, soft prefix, no Pertahankan |
| Several alternatives above 0.6 | All returned in descending score order; `max_items` cuts the list |
| Criterion not answered | Never selected; alternative skipped if all its criteria are missing |
| V high, Konseling not selected | Konseling text still appended |
| Weights | Eight values sum to 1.0 |
| Legacy row | Old category string renders without error |

## Step 10: report back

Tell the user: the files changed, the migration name, test results (before and after), anything in the code that differed from this plan, and the admin action needed for retraining.

## Out of scope, but affects the new logic

These are known issues from the project doc. Do not fix them here. Report if they are confirmed.

- Seed question q05 (screen use before bed) has factor_key `study_hours`. It will now push "Belajar" recommendations from screen-use answers. Verify in the live DB.
- Seed questions q01 to q03 all map to `sleep_hours`, and only the last answer is kept.
- Validation leakage in `train_weights` (weights fitted on all rows, metrics on a holdout those rows include).
- Missing factors become 0.0 inside V.
