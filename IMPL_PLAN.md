# Implementation Plan: DB-Backed Question Bank & Portal Admin Wiring

- **Created:** 2026-10-28 15:30
- **Last Updated:** 2026-10-28 15:32
- **Status:** Planning (ready to implement)
- **Overall Progress:** 0/17 tasks complete (0%)
- **Target Branch/PR:** `dev` (current branch; no PR yet)

---

## Resume Instructions

**Current focus right now:** `P0-01` — re-verify the baseline, then start `P1-01` (seed data migration).

Read this section first; it is enough to start cold.

1. Work from repo root `C:\coding_stuff\student-anxiety-SAW` on Windows/PowerShell. Use `venv\Scripts\python.exe` (Python 3.12.10). Do **not** use `.venv/` (3.14, missing packages).
2. Run the baseline checks before touching anything:
   ```powershell
   venv\Scripts\python.exe manage.py check
   $env:DATABASE_URL="sqlite:///:memory:"
   venv\Scripts\python.exe manage.py test apps.core apps.analysis
   venv\Scripts\python.exe -m pytest apps/analysis/tests -q
   ```
   Expected baseline: `check` clean, Django tests green (41 at time of writing: 33 before the seed exists), `pytest` 12 passed.
3. There are **uncommitted changes** on `dev` from the previous session that already fix the assessment routes. They are the foundation for this work:
   `apps/core/views.py`, `apps/core/templates/core/assessment.html`, `apps/core/templates/core/result.html`, `apps/core/tests.py`, `apps/analysis/views.py`, `apps/analysis/services/recommendations.py`, `static/js/assessment.js`, `static/js/result.js`, `theme/static/css/dist/styles.css`.
   **Do not revert or `git checkout` these.** Build on top of them.
4. `.env` points `DATABASE_URL` at Supabase. For local runs/tests override it:
   ```powershell
   $env:DATABASE_URL="sqlite:///:memory:"     # tests
   $env:DATABASE_URL="sqlite:///test_local.db" # local manual checks (may already have core tables + seed rows)
   ```
5. Execute phases **in order**: P1 (seed) → P2 (API + view) → P3 (UI) → P4 (tests) → P5 (docs + remote migrate + E2E).
6. **Gotchas that will bite you:**
   - `apps/` has no `__init__.py`, so bare `manage.py test` finds 0 tests. Always pass dotted labels (`apps.core`).
   - Bare `pytest -q` at repo root errors collecting `scripts/test_*.py` and `tests_tmp/test_*.py`. Use `pytest apps/analysis/tests`.
   - The real analysis-run path is `/api/v1/analysis/analysis/runs/<uuid>/` (the app `api_urls.py` prefixes with `analysis/` again). The assessment flow uses `/api/v1/analysis/assess/` and `/api/v1/analysis/results/public/<uuid>/`. Do not use the run endpoints for `/result/<id>/`.
   - `migrate` with no app label against Supabase fails in `analysis.0002` (`bigint` → `uuid`). Only run `migrate core`.
   - `QUESTION_SUBMIT_URL` does not exist yet in `saw_dss/settings.py`.
   - Tailwind: `theme/static_src/node_modules` is **not** committed but was installed in the last session. If `manage.py tailwind build` fails with `rimraf is not recognized`, run `npm install --no-audit --no-fund` in `theme/static_src` first.
   - Pagination of the portal table is `PAGE_SIZE = 5` in `apps/core/question_data.py`; the seed adds exactly 5 questions, so pagination tests will now cross a page boundary.

---

## Goal & Success Criteria

**Goal:** Make the database the single source of truth for assessment questions, and make the portal admin at `/portal/admin/pertanyaan/` a working CRUD UI that writes to that database.

**Why:** Today both public pages render hardcoded placeholders from two *different* static sources (`apps/core/content.py` for `/assessment/`, `apps/core/question_data.py::_QUESTIONS_STUB` for the portal table). The portal modal cannot save anything (`data-submit-url=""`, no API), and the modal fields do not match the model, so even a wired form could not produce a question that participates in SAW scoring.

**Definition of done:**
1. `manage.py migrate core` on the configured Supabase DB creates `core_questionsection`, `core_question`, `core_questionoption` and seeds the 5 PSQI questions with `factor_key`/`question_type`.
2. `/assessment/` renders those 5 questions and their real option labels (not "Section Card 1" / "Pertanyaan placeholder 1").
3. `/portal/admin/pertanyaan/` lists the same 5 questions, renders `data-submit-url="/api/v1/core/questions/"`, and lets a staff user create / edit / delete questions and options; changes persist and appear on `/assessment/` after reload.
4. Saving a question with `question_type=factor` + `factor_key` changes which SAW factor the answer feeds (`apps/analysis/views.py::map_answers`), and `question_type=symptom` feeds the symptom branch.
5. Non-staff users get 403 from the question API; anonymous users get 403/401.
6. All suites green: `manage.py test apps.core apps.analysis`, `pytest apps/analysis/tests`, `manage.py check`, `makemigrations --check`.
7. `docs/CONTRACT.md` documents the new endpoint and the `Question`/option shapes.

**Non-goals (explicitly out of scope):**
- Reconciling option values (0–3) with `scoring`'s raw ranges (see Risks R4).
- Building a project-level criteria editor; this is only the assessment question bank.
- Changing SAW math, decision thresholds, or the results payload.
- Reworking the result page design.

---

## Key Decisions

| # | Decision | Rationale |
|---|---|---|
| D1 | **DB is the single source of truth.** `content.SECTIONS` and `question_data._QUESTIONS_STUB` stay only as fallbacks when the `core` tables are missing (`DatabaseError`). | Keeps `/assessment/` and the portal from 500ing before migrations, without letting stale static data masquerade as real data. |
| D2 | **Seed via data migration `apps/core/migrations/0002_seed_questions.py`**, not a management command or fixture. | Runs automatically everywhere (`migrate core`, test DB creation, deploy). Idempotent via `get_or_create`. |
| D3 | **Seed section titles from the admin stub** ("Durasi Tidur", "Latensi Tidur", "Gangguan Tidur", "Kebugaran Pagi", "Higienitas Layar") instead of "Section 01"… | The portal table renders `section` and `judul`; using the title for both would duplicate text. Also aligns seeded data with the existing `AdminQuestionsTests.test_admin_melihat_daftar_pertanyaan` expectation of "Durasi Tidur". |
| D4 | **New staff-only API at `/api/v1/core/questions/`** with `POST`/`GET` list and `PATCH`/`DELETE` detail keyed by question `code` (slug). | Matches the JS client's existing URL construction (`submitUrl + id + "/"`), keeps IDs human-readable, avoids exposing integer PKs (CONTRACT §4). |
| D5 | **Replace the modal's "Tipe Kriteria SAW (benefit/cost)" with "Jenis Pertanyaan" (factor/symptom) + "Faktor / Gejala" (`factor_key`).** | `Question` has no benefit/cost field; direction is hardcoded per factor in `scoring.FACTOR_DIRECTIONS`. Without `question_type`/`factor_key` the form cannot express what `map_answers` needs. |
| D6 | **Section dropdown is fed by `QuestionSection` rows, and a blank `section_code` + filled `judul` creates a new section** (slugified code, `order = max+1`). | Today the dropdown is derived from existing questions, so the very first section can never be created from the UI. |
| D7 | **Distinguish "tables missing" from "tables present but empty".** `DatabaseError` → stub fallback; empty queryset → real empty state with the "Tambah Pertanyaan" CTA. | Current code silently shows stub data for an empty DB, which hides whether a save worked. |
| D8 | **DELETE hard-deletes the question** (options cascade). "Nonaktif" remains the soft-delete path and is what `/assessment/` and scoring filter on (`is_active=True`). | Matches the delete modal copy ("Ya, Hapus Permanen"); the active toggle already provides deactivation. |
| D9 | **Keep the honest 503** from `map_answers` when the question bank is truly empty. Do not fabricate a low-risk result. | Already established; seed makes it unreachable in normal operation but it stays as a safety net. |
| D10 | **Add `apps/core/admin.py` as an optional final task.** | Gives superusers a fallback at `/admin/`; not required for the portal flow. |

---

## Constraints & Assumptions

- **Python/Django:** Django 5.2.17, DRF 3.16.1, SQLite for tests, Supabase/Postgres for the configured DB.
- **Windows/PowerShell** only; no POSIX shell assumptions. Quote paths.
- **UUID contract:** `apps/core` models use BigAutoField PKs internally, but the API/UI keys on string `code` (slug). Do not expose integer PKs. (Note this is a deliberate exception to CONTRACT §4's UUID rule, justified by human-readable question codes; flag it in the CONTRACT update.)
- **Contract changes need cross-owner sign-off** (`docs/CONTRACT.md` header). The new endpoint is additive, but the doc update should be called out in the PR.
- **No client-side scoring:** the portal only edits config rows; `/assessment/` still POSTs answers to `/api/v1/analysis/assess/`.
- **Seed content** is taken verbatim from `tests_tmp/seed_core.py` (question text, hints, option labels, 0–3 values, factor keys). That file is the reference; do not invent new wording.
- **Test DB** is created from migrations, so after P1-01 every test starts with 5 seeded questions. Existing tests that assume an empty bank must be updated (P4-01).

---

## Architecture Overview

```
Admin UI (portal)                         Public UI
/portal/admin/pertanyaan/                 /assessment/
  admin_questions view                      assessment view
  + question_modal partial                  + _sections_from_db()
  + admin_questions.js                      + content.SECTIONS fallback
        |  fetch JSON                             |
        v                                         v
/api/v1/core/questions/                   /api/v1/analysis/assess/  (POST answers)
  apps/core/api_views.py                    apps/analysis/views.py
  IsAdminUser                               map_answers() -> factor_key/question_type
        |                                         |
        v                                         v
  QuestionSection / Question / QuestionOption  scoring.assess_student() -> session
        ^                                         |
        | 0002_seed_questions (5 PSQI rows)       v
        |                                   /api/v1/analysis/results/public/<id>/
        |                                         |
        +---------------- both read -------------+--> /result/<id>/ (static/js/result.js)
```

**Data flow for an edit:** portal form → `POST/PATCH /api/v1/core/questions/` → `Question`/`QuestionOption` rows → `/assessment/` renders them → student answers POST to `/api/v1/analysis/assess/` → `map_answers()` reads `Question.factor_key` + `question_type` → SAW result.

**Files touched:**

| File | Action |
|---|---|
| `apps/core/migrations/0002_seed_questions.py` | create |
| `apps/core/api_views.py` | create |
| `apps/core/api_urls.py` | create |
| `apps/core/admin.py` | create (optional) |
| `apps/core/views.py` | modify `admin_questions`, extract helper |
| `apps/core/templates/core/admin_questions.html` | modify table |
| `apps/core/templates/core/partials/question_modal.html` | modify fields |
| `static/js/admin_questions.js` | modify payload/fill logic |
| `saw_dss/settings.py` | add `QUESTION_SUBMIT_URL` |
| `saw_dss/urls.py` | include `api/v1/core/` |
| `apps/core/tests.py` | update + add tests |
| `docs/CONTRACT.md` | document endpoint/shape |
| `theme/static/css/dist/styles.css` | regenerate (artifact) |

---

## Dependencies

- **Internal:** `apps.core.models.QuestionSection/Question/QuestionOption` (already committed in `472d370`), `apps.analysis.services.saw.RISK_FACTORS`/`SYMPTOMS`, `apps.analysis.services.parameters.SYMPTOM_SCALES`, `apps/analysis/views.py::map_answers`.
- **External:** none new. DRF already installed; `IsAdminUser` is part of DRF.
- **Ordering:** P1 before P2 (tests/seed interplay), P2 before P3 (JS needs a real URL), P3 before P4-03 (Tailwind), P5 after P4.
- **Blocker:** remote Supabase state. `core.0001_initial` is unapplied. If the `core_*` tables already exist without a migration record, use `migrate core --fake-initial` (see P1-02).

---

## Implementation Phases

### Phase 0 — Baseline & Safety

#### [ ] P0-01 — Confirm baseline and protect uncommitted work

- **Description:** Run `manage.py check`, `manage.py test apps.core apps.analysis`, and `pytest apps/analysis/tests`. Record the counts. Inspect `git status --short` and confirm the 9 modified files listed in Resume Instructions are present. Optionally create a local commit/stash marker before starting (ask the user first — do not commit unprompted).
- **Files:** none (read-only).
- **Dependencies:** none.
- **Acceptance Criteria:** `check` clean; Django suite green; `pytest apps/analysis/tests` 12 passed; `git status` matches the expected file list.
- **Notes/Session:**

---

### Phase 1 — Data Layer (seed + remote migrate)

#### [ ] P1-01 — Add idempotent seed data migration

- **Description:** Create `apps/core/migrations/0002_seed_questions.py` with `dependencies = [("core", "0001_initial")]`. Forward function `seed_questions(apps, schema_editor)`:
  - For each of the 5 rows in `tests_tmp/seed_core.py`, build:
    - `QuestionSection.objects.get_or_create(code="section_01".."section_05", defaults={"title": <stub judul>, "description": <same judul>, "order": 1..5})`.
      Titles/descriptions: `Durasi Tidur`, `Latensi Tidur`, `Gangguan Tidur`, `Kebugaran Pagi`, `Higienitas Layar`.
    - `Question.objects.get_or_create(code="q01".."q05", defaults={"section": sec, "text": ..., "hint": ..., "order": 1, "factor_key": ..., "question_type": "factor", "is_active": True})`.
      Factor keys: `q01/q02/q03 -> sleep_hours`, `q04 -> physical_activity`, `q05 -> study_hours_per_day`.
    - Four `QuestionOption.objects.get_or_create(question=q, code="A".."D", defaults={"label": ..., "value": 0..3, "order": 0..3})` using the exact labels/values from `tests_tmp/seed_core.py`.
  - Do **not** overwrite existing rows (use `defaults` only), so re-running does not clobber admin edits.
  - Reverse function deletes `QuestionSection` rows with codes `section_01..section_05` (cascades questions/options). Do not delete anything else.
  - Use `apps.get_model("core", "Question")` etc., not direct imports.
- **Files:** create `apps/core/migrations/0002_seed_questions.py`.
- **Dependencies:** P0-01.
- **Acceptance Criteria:**
  - `manage.py makemigrations --check --dry-run` → "No changes detected".
  - Fresh SQLite DB: `migrate core` then shell shows `Question.objects.count() == 5`, `QuestionOption.objects.count() == 20`.
  - Running `migrate core` twice is a no-op (no duplicates).
  - `migrate core zero` then `migrate core` restores the 5 rows cleanly.
- **Notes/Session:**

#### [ ] P1-02 — Apply `core` migrations to Supabase

- **Description:** Check current state with `venv\Scripts\python.exe manage.py showmigrations core` using the configured `.env`. Then run `venv\Scripts\python.exe manage.py migrate core`. If `0001_initial` reports "table already exists" (tables created manually earlier), run `manage.py migrate core --fake-initial`. **Never** run bare `migrate` (it will fail in `analysis.0002`).
- **Files:** none (DB state).
- **Dependencies:** P1-01.
- **Acceptance Criteria:** `showmigrations core` shows `[X] 0001_initial` and `[X] 0002_seed_questions`; `manage.py shell -c "from apps.core.models import Question; print(Question.objects.count())"` prints 5 (or more if admins already added rows).
- **Notes/Session:** This is the task that actually removes the placeholders in production. If credentials/network are unavailable, mark `[!]` blocked and note it in Handoff Notes.

---

### Phase 2 — CRUD API + Admin View

#### [ ] P2-01 — Implement `apps/core/api_views.py`

- **Description:** Staff-only JSON API. Keep it small; a DRF `APIView` pair is enough (no need for routers/serializers if manual validation is clearer).
  - `QuestionListCreateView(APIView)`, `permission_classes = [IsAdminUser]`:
    - `GET`: return `{"count": n, "results": [<question>]}` (plain list is also acceptable since the portal does not consume GET; prefer consistency with the existing paginated contract via `PageNumberPagination`).
    - `POST`: create.
  - `QuestionDetailView(APIView)`, `permission_classes = [IsAdminUser]`:
    - `PATCH`: partial update by `code`.
    - `DELETE`: hard delete; return 204.
  - **Request payload shape** (must match what `admin_questions.js` sends):
    ```json
    {
      "section_code": "section_01",
      "judul": "Durasi Tidur",
      "teks": "Berapa rata-rata durasi tidur Anda setiap malam?",
      "catatan": "Dihitung saat benar-benar terlelap hingga pagi.",
      "question_type": "factor",
      "factor_key": "sleep_hours",
      "aktif": true,
      "opsi": [
        {"kode": "A", "label": "< 5 jam", "bobot": 3},
        {"kode": "B", "label": "5-6 jam", "bobot": 2},
        {"kode": "C", "label": "7-8 jam", "bobot": 0},
        {"kode": "D", "label": "> 9 jam", "bobot": 1}
      ]
    }
    ```
  - **Validation rules:**
    - `teks` required, non-empty; `judul` required only when `section_code` is empty.
    - `section_code` must exist if provided; otherwise `slugify(judul)` (handle collisions with a numeric suffix), `title = judul`, `order = (max order) + 1`.
    - `question_type ∈ {"factor", "symptom"}`; `factor_key` must be in `saw.RISK_FACTORS` for `factor` and in `{"anxiety", "burnout", "stress"}` (or the `saw.SYMPTOMS` keys) for `symptom`. Unknown → 400 `{"factor_key": ["..."]}`.
    - `opsi` must contain exactly `A,B,C,D`, unique codes, non-empty labels, integer `bobot` 0–4 (UI restricts 0–3, server accepts 0–4 to stay compatible with the model).
    - Options are upserted by `(question, code)` via `update_or_create`; extra option codes in the DB are left alone (or deactivated — pick one and document it; recommendation: leave alone to avoid destructive surprises).
  - **Response shape:** the same object shape as the portal's `questions-data` JSON (see P2-04), so the JS could re-render without a reload later.
  - Wrap DB writes in `transaction.atomic()`.
- **Files:** create `apps/core/api_views.py`.
- **Dependencies:** P1-01 (models/migrations), `apps/analysis/services/saw.py`.
- **Acceptance Criteria:** covered by P4-02 tests; manual `curl`/shell POST as staff returns 201 and creates section+question+options.
- **Notes/Session:** `map_answers()` lowercases `factor_key`; store lowercase keys exactly as in `saw.RISK_FACTORS`.

#### [ ] P2-02 — Wire URLs

- **Description:** Create `apps/core/api_urls.py` with `app_name = "core-api"` and:
  ```python
  path("questions/", QuestionListCreateView.as_view(), name="question-list"),
  path("questions/<slug:code>/", QuestionDetailView.as_view(), name="question-detail"),
  ```
  Mount in `saw_dss/urls.py`: `path("api/v1/core/", include("apps.core.api_urls"))`.
- **Files:** create `apps/core/api_urls.py`; modify `saw_dss/urls.py`.
- **Dependencies:** P2-01.
- **Acceptance Criteria:** `reverse("core-api:question-list") == "/api/v1/core/questions/"`; `manage.py check` clean; `/api/schema/` still generates.
- **Notes/Session:**

#### [ ] P2-03 — Add `QUESTION_SUBMIT_URL` setting

- **Description:** In `saw_dss/settings.py`, add `QUESTION_SUBMIT_URL = "/api/v1/core/questions/"` near the other app settings (after `REST_FRAMEWORK` is fine). Do not hardcode it in the template.
- **Files:** modify `saw_dss/settings.py`.
- **Dependencies:** P2-02.
- **Acceptance Criteria:** `settings.QUESTION_SUBMIT_URL` resolves; the portal page emits a non-empty `data-submit-url`.
- **Notes/Session:**

#### [ ] P2-04 — Rework `admin_questions` view

- **Description:** In `apps/core/views.py`:
  - Add `@ensure_csrf_cookie` to `admin_questions`.
  - Extract a helper `_question_rows_from_db()` returning `None` on `DatabaseError` and `[]` on an empty table. Use `None` → `qd.get_questions()` stub; `[]` → real empty list.
  - For each DB question emit:
    ```python
    {
      "id": q.code, "no": q.order or 0,
      "section": q.section.title, "section_code": q.section.code,
      "judul": q.section.title,          # keep for backwards-compatible JS
      "teks": q.text, "catatan": q.hint,
      "opsi": [{"kode", "label", "bobot", "teks"}...],
      "aktif": q.is_active,
      "tanggal": ..., "jam": ...,
      "tipe": q.question_type, "faktor": q.factor_key,
    }
    ```
  - `section_options` from `QuestionSection.objects.order_by("order")` → `[{"value": code, "label": f"{title}"}]` (no "Section 01" duplication).
  - Add `factor_options` for the modal: the 6 `saw.RISK_FACTORS` plus `anxiety`/`burnout`/`stress`, each `{"value", "label", "group": "factor"|"symptom"}`. Labels may be humanized keys (e.g. `sleep_hours` → "Jam tidur") — keep them in Python, not JS.
  - Keep pagination (`qd.PAGE_SIZE`).
- **Files:** modify `apps/core/views.py`.
- **Dependencies:** P1-01 (sections exist), P2-03.
- **Acceptance Criteria:** portal page renders seeded rows with correct `section_code`/`faktor`; empty DB (tables migrated, no rows) shows "Belum ada pertanyaan…" and not stub rows; missing tables still fall back to stub.
- **Notes/Session:** `AdminQuestionsTests.test_modal_tambah_dan_edit_tersedia` currently asserts `"Section 01"` in `section_options`; it must change to the new section titles (P4-01).

---

### Phase 3 — Portal UI

#### [ ] P3-01 — Update `question_modal.html`

- **Description:**
  - Section field: `name="section_code"`, `id="question-section"`, options from `section_options`, first option `value=""` labelled "Buat section baru…".
  - **Replace** the `name="type"` benefit/cost select with:
    - `name="question_type"` (`factor`/`symptom`, labels "Faktor Risiko" / "Gejala").
    - `name="factor_key"` populated from `factor_options`, using `<optgroup label="Faktor">` / `<optgroup label="Gejala">`.
  - Rework the "Judul Section" input into "Judul Section Baru (opsional)" — required by the JS only when `section_code` is empty. Keep `name="judul"`.
  - Keep `teks`, `catatan`, `aktif`, and the 4 option rows unchanged.
  - Update the helper text under `question_type` from "Menentukan arah normalisasi SAW" to something accurate ("Faktor masuk ke skor V; gejala masuk ke skor S").
  - Keep `data-submit-url="{{ question_submit_url }}"` and `{% csrf_token %}`.
- **Files:** modify `apps/core/templates/core/partials/question_modal.html`.
- **Dependencies:** P2-04 (`section_options`, `factor_options` in context).
- **Acceptance Criteria:** modal contains `id="question-type"`, `id="question-factor"`, no `value="benefit"`; Tailwind classes present after rebuild.
- **Notes/Session:**

#### [ ] P3-02 — Update `static/js/admin_questions.js`

- **Description:**
  - Remove `var TIPE = ["benefit", "cost"]`.
  - `fillForm(q)`: set `section_code` (`q.section_code`), `question_type` (`q.tipe`), `factor_key` (`q.faktor`), `judul`, `teks`, `catatan`, `aktif`, options.
  - `collect()`: validate `teks`; require `section_code` **or** `judul`; require `question_type` ∈ `["factor","symptom"]`; require `factor_key` non-empty; keep 0–3 integer option validation.
  - Payload keys: `section_code`, `judul`, `teks`, `catatan`, `question_type`, `factor_key`, `aktif`, `opsi` (remove `section` and `type`).
  - When the section select changes, if a real section is chosen, clear/disable `judul` (and vice versa) so the UI cannot send both ambiguously. Update the required-ness message accordingly.
  - Keep POST/PATCH/DELETE flow and `X-CSRFToken`; keep the preview-mode message only for the missing-`submitUrl` case.
  - Use `encodeURIComponent(form.dataset.questionId)` when building detail URLs.
- **Files:** modify `static/js/admin_questions.js`.
- **Dependencies:** P3-01, P2-02.
- **Acceptance Criteria:** creating/editing from the browser hits `POST/PATCH /api/v1/core/questions/` and reloads with the saved row; no console errors; `benefit`/`cost` strings gone.
- **Notes/Session:** The JS sends `bobot`; the API maps it to `QuestionOption.value`. Do not rename to `value` unless P2-01 is updated too.

#### [ ] P3-03 — Update `admin_questions.html` table

- **Description:**
  - "Section & Judul" cell: render `{{ q.section }}` once if `q.section == q.judul`, otherwise section on line 1 and `{{ q.judul }}` line 2.
  - Add a badge in that cell (or a new "Jenis" column): `Faktor · {{ q.faktor }}` or `Gejala · {{ q.faktor }}` based on `q.tipe`.
  - If adding a column, update the header row, the empty-state `colspan` (currently `7`), and `min-w-[1000px]`.
  - Keep `data-question-id="{{ q.id }}"`, the toggle button (`data-action="toggle-status"` — note: currently has no JS handler; either wire it to PATCH `aktif` in P3-02 or leave as-is and note it), and the edit/delete actions.
- **Files:** modify `apps/core/templates/core/admin_questions.html`.
- **Dependencies:** P2-04.
- **Acceptance Criteria:** no duplicated section title; badge shows factor key; table renders with 5 seeded rows; empty-state colspan matches the column count.
- **Notes/Session:** The status toggle currently does nothing in JS. Wiring it is a nice-to-have: PATCH `{aktif: !current}`. If skipped, add a `data-action` no-op note to Handoff.

#### [ ] P3-04 — Rebuild Tailwind

- **Description:** If needed, `npm install --no-audit --no-fund` in `theme/static_src`, then `venv\Scripts\python.exe manage.py tailwind build` from repo root. Verify new classes (e.g. `optgroup`-adjacent utility classes, badge classes) exist in `theme/static/css/dist/styles.css`.
- **Files:** regenerate `theme/static/css/dist/styles.css`.
- **Dependencies:** P3-01, P3-03 (classes are scanned from templates/JS).
- **Acceptance Criteria:** build exits 0 (the Browserslist warning is harmless); `Select-String` finds the new classes; no `staticfiles/` warning at runtime that breaks pages.
- **Notes/Session:** The build command may return exit code 1 on PowerShell solely because npm writes to stderr; confirm by checking the artifact timestamp/content, not the exit code alone.

---

### Phase 4 — Tests

#### [ ] P4-01 — Update tests affected by the seed

- **Description:** With P1-01 applied, every test DB has 5 questions. Fix:
  - `AssessmentRouteTests.test_halaman_asesmen_memakai_fallback_tanpa_data_db` — either delete all `Question`/`QuestionSection` rows first and assert the `content.SECTIONS` fallback, or rename/repurpose it to assert the seeded questions render. Keep one test that genuinely covers the empty-DB fallback.
  - `AssessmentApiTests.test_menolak_asesmen_tanpa_bank_pertanyaan` — must `Question.objects.all().delete()` before POSTing to get 503.
  - `AdminQuestionsTests.test_modal_tambah_dan_edit_tersedia` — assert seeded section titles instead of `"Section 01"`.
  - `AdminQuestionsTests.test_dropdown_tipe_kriteria_tersedia` — replace with assertions for `id="question-type"`, `value="factor"`, `value="symptom"`, and no `value="benefit"`.
  - `test_pagination_halaman_kedua` — with exactly 5 seeded rows and `PAGE_SIZE=5`, page 2 is empty but still 200; if more rows are added in tests, adjust.
- **Files:** modify `apps/core/tests.py`.
- **Dependencies:** P1-01, P2-04, P3-01.
- **Acceptance Criteria:** `manage.py test apps.core apps.analysis` green.
- **Notes/Session:**

#### [ ] P4-02 — Add question CRUD API tests

- **Description:** New `QuestionApiTests(TestCase)` in `apps/core/tests.py`:
  - `test_staff_bisa_membuat_pertanyaan_dan_section_baru` — POST with `section_code=""`, `judul="Bagian Baru"` → 201; section auto-created with slug code; 4 options persisted.
  - `test_staff_bisa_mengubah_opsi` — PATCH existing `q01` with changed labels/values → 200; DB reflects changes; option row count stable (no duplicates).
  - `test_staff_bisa_menghapus_pertanyaan` — DELETE `q05` → 204; question + options gone.
  - `test_non_staff_ditolak` — force_login non-staff → 403 for POST/PATCH/DELETE.
  - `test_anonim_ditolak` — no login → 403 (DRF `IsAdminUser` returns 403 for anonymous with session auth; assert 401/403 explicitly).
  - `test_factor_key_tidak_valid_ditolak` — `factor_key="bukan_faktor"` → 400 with a message naming `factor_key`.
  - `test_opsi_tidak_lengkap_ditolak` — missing `D` → 400.
  - `test_tabel_kosong_menampilkan_empty_state` — delete all questions, GET portal page, assert empty-state text and that stub text ("Latensi Tidur (stub)"/"Section 02") is absent, while `DatabaseError` mocked still yields stub.
- **Files:** modify `apps/core/tests.py`.
- **Dependencies:** P2-01, P2-02, P3-02.
- **Acceptance Criteria:** all new tests pass; no test relies on ordering side effects.
- **Notes/Session:** Use `self.client.post(url, data=json.dumps(payload), content_type="application/json")`.

#### [ ] P4-03 — Run all suites + checks

- **Description:**
  ```powershell
  venv\Scripts\python.exe manage.py check
  $env:DATABASE_URL="sqlite:///:memory:"
  venv\Scripts\python.exe manage.py test apps.core apps.analysis
  venv\Scripts\python.exe manage.py makemigrations --check --dry-run
  venv\Scripts\python.exe -m pytest apps/analysis/tests -q
  ```
  Do **not** run bare `pytest`. Do not treat the known `apps.projects.tests` baseline failures as regressions.
- **Files:** none.
- **Dependencies:** P4-01, P4-02, P3-04.
- **Acceptance Criteria:** all green; `makemigrations --check` reports no changes.
- **Notes/Session:**

---

### Phase 5 — Docs, Remote Verification, Optional Admin

#### [ ] P5-01 — Document the new endpoint in `docs/CONTRACT.md`

- **Description:** Add a short §3.4 "Question bank (assessment config)" with:
  - `GET|POST /api/v1/core/questions/`, `PATCH|DELETE /api/v1/core/questions/{code}/`.
  - Auth: `IsAdminUser` (staff).
  - Request/response shape from P2-01.
  - A note that question **codes** (slugs like `q01`) are the API keys, deliberately not UUIDs, because they are stable human-readable identifiers in the assessment payload.
  - A note that `factor_key`/`question_type` determine SAW mapping and must stay aligned with `saw.RISK_FACTORS`/`SYMPTOMS`.
  - Ask for cross-owner sign-off per the doc header (the change is additive).
- **Files:** modify `docs/CONTRACT.md`.
- **Dependencies:** P2-01.
- **Acceptance Criteria:** doc matches the implemented shapes exactly; no stale claims about missing endpoints.
- **Notes/Session:**

#### [ ] P5-02 — End-to-end verification against the configured DB

- **Description:** With `.env` (Supabase) active:
  1. `manage.py showmigrations core` → both applied.
  2. `manage.py shell -c` count questions/options.
  3. GET `/assessment/` with a `Client` → 200, response contains the 5 seeded question texts and real option labels, and **not** "Pertanyaan placeholder".
  4. Log in as a staff user, GET `/portal/admin/pertanyaan/` → `data-submit-url="/api/v1/core/questions/"`.
  5. POST a new question via the API, GET `/assessment/` → new question appears; PATCH it → text updates; DELETE it → disappears.
  6. POST one full set of answers to `/api/v1/analysis/assess/` → 200 with `run_id`; GET `/result/<id>/` → 200; GET the public result JSON → 200 with `category_label`.
  7. Confirm the answer for a question whose `factor_key` was edited drives the expected key in `factor_scores`.
- **Files:** none.
- **Dependencies:** P1-02, P4-03.
- **Acceptance Criteria:** every step passes; capture the exact commands/output in the Progress Log.
- **Notes/Session:** Clean up test-created rows (delete the ad-hoc question, clear `django_session` if using a shell `Client`).

#### [ ] P5-03 — (Optional) Register core models in Django admin

- **Description:** Create `apps/core/admin.py`: `QuestionSectionAdmin` with `QuestionInline` (and `QuestionOptionInline` nested via a second inline isn't supported natively — use a `QuestionOptionInline` on `QuestionAdmin` instead). Set `list_display`, `list_filter`, `search_fields`, `list_editable` for `order`/`is_active`. This gives superusers a fallback at `/admin/core/question/`.
- **Files:** create `apps/core/admin.py`.
- **Dependencies:** P1-01.
- **Acceptance Criteria:** `/admin/core/question/` loads; editing an option there changes `/assessment/`.
- **Notes/Session:** Optional — skip if time-constrained; the portal is the primary surface.

---

## Current Focus

**`P0-01` → `P1-01`.**

Start by running the baseline commands in Resume Instructions step 2 and confirming the uncommitted route fixes are intact. Then write `apps/core/migrations/0002_seed_questions.py` using `tests_tmp/seed_core.py` as the literal data source, with section titles from the admin stub. Do not start the API/UI until the seed migrates cleanly on a fresh SQLite DB and twice in a row without duplicating rows.

---

## Progress Log

- `[2026-10-28 15:30] [Planning session]` — Diagnosed why the portal questions are still placeholders: `core.0001_initial` unapplied on Supabase, no question CRUD endpoint / `QUESTION_SUBMIT_URL`, modal fields don't match `Question` (no `factor_key`/`question_type`), no `apps/core/admin.py`. User chose "wire portal admin + seed" and "factor/symptom + factor_key". Plan created.
- `[2026-10-28 15:30] [Planning session]` — (Prior session, uncommitted) Fixed assessment routes: DB-missing fallback, `Prefetch`, per-question options, `ensure_csrf_cookie`, public result endpoint, CSRF header in `assessment.js`, hardened assess API. Tests: 33 `apps.core` + 12 `pytest`.
- `[2026-10-28 15:32] [Build session]` — Moved the plan from the Plan-mode location to `docs/plans/IMPL_PLAN.md` (now the canonical copy). No code changed; all tasks remain TODO.

---

## Blockers & Risks

| # | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | **Supabase migrate fails** because `core_*` tables already exist without a migration record, or network/credentials are unavailable. | Placeholders persist; E2E blocked. | `showmigrations core` first; use `migrate core --fake-initial` if tables exist. If unreachable, mark P1-02/P5-02 `[!]` and continue local work. **Never** run bare `migrate` (fails in `analysis.0002`). |
| R2 | **Seed migration is irreversible in practice** if admins have edited seeded rows and the reverse runs. | Data loss on `migrate core zero`. | Reverse deletes only `section_01..05`; documented. Do not run `zero` in production. |
| R3 | **Contract drift:** new `/api/v1/core/` endpoint + code-keyed IDs are not in `docs/CONTRACT.md`. | Team integration breakage / sign-off friction. | P5-01; additive change; flag in PR. |
| R4 | **Scoring damping:** option values are 0–3 while `scoring` expects raw ranges (`sleep_hours` 0–12, `academic_performance` 0–100, `anxiety_score` 0–21, etc.). | V/S magnitudes cluster low; categories may skew to low risk even for bad answers. | Out of scope here. Flag explicitly in Handoff Notes and the PR; propose a follow-up (either option `value` carries the raw unit, or `criterion_ranges`/`SYMPTOM_SCALES` are recalibrated). |
| R5 | **`question_type`/`factor_key` mismatch** silently produces wrong SAW inputs. | Results look plausible but aren't. | Server-side validation against `saw.RISK_FACTORS`/`SYMPTOMS`; test for invalid keys; badge in the table so admins can see the mapping. |
| R6 | **Option upsert can leave stale options** if the UI ever sends fewer than 4. | Assessment shows deleted choices. | Enforce exactly A–D in the API; P4-02 test for missing option. |
| R7 | **Status toggle in the table has no JS handler** (pre-existing). | Toggle looks interactive but does nothing. | Optional: PATCH `{aktif}` in P3-02, or note it as a known gap. |
| R8 | **`PAGE_SIZE=5` + exactly 5 seeded rows** makes the portal table look broken (page 2 empty). | Minor UX confusion in tests/manual checks. | Acceptable; add a note or bump `PAGE_SIZE` if the admin adds many questions. |

---

## Testing Plan

**Automated**
- `apps/core/tests.py` (Django `TestCase`):
  - Existing route tests adapted to the seed (P4-01).
  - New CRUD/validation/403 tests (P4-02).
  - Fallback vs empty-state test with `mock.patch.object(QuestionSection.objects, "filter", side_effect=DatabaseError(...))`.
- `apps/analysis/tests` (`pytest`, pure SAW/insights) — must stay 12 passed; no changes expected.
- `apps/projects/tests` — known baseline: 3 failures + 1 error, unrelated. Do not "fix" as part of this work.

**Manual**
- Portal: create → edit → toggle → delete, with page reload after each.
- Public: `/assessment/` renders DB rows; answering + submit redirects to `/result/<id>/`; result page shows V/S/category/recommendations.
- Cross-check: change `factor_key` of `q01` from `sleep_hours` to `physical_activity`, submit answers, confirm `factor_scores` key changes.

**Commands**
```powershell
venv\Scripts\python.exe manage.py check
$env:DATABASE_URL="sqlite:///:memory:"
venv\Scripts\python.exe manage.py test apps.core apps.analysis
venv\Scripts\python.exe manage.py makemigrations --check --dry-run
venv\Scripts\python.exe -m pytest apps/analysis/tests -q
venv\Scripts\python.exe manage.py tailwind build
```

---

## Verification Checklist

- [ ] `core.0001_initial` and `core.0002_seed_questions` applied on Supabase (`showmigrations core`).
- [ ] 5 seeded questions with 4 options each exist in the DB; `factor_key` and `question_type` populated.
- [ ] `/assessment/` shows seeded text/labels, not `Section Card 1` / `Pertanyaan placeholder`.
- [ ] `/portal/admin/pertanyaan/` emits `data-submit-url="/api/v1/core/questions/"` and lists the seeded rows.
- [ ] Create/edit/delete from the portal persists (verified by reload and by querying the DB).
- [ ] Non-staff → 403 on all question API methods; anonymous → 403/401.
- [ ] Invalid `factor_key` / incomplete options → 400 with a field-level error.
- [ ] Empty question table → portal empty state (not stub); missing table → stub fallback.
- [ ] Full assess → result flow still 200 end-to-end.
- [ ] `manage.py check`, `makemigrations --check`, Django suite, `pytest apps/analysis/tests` all green.
- [ ] Tailwind artifact regenerated and contains new classes.
- [ ] `docs/CONTRACT.md` updated and called out for sign-off.
- [ ] No new files under `tests_tmp/` or `scripts/` are needed; do not commit scratch scripts.

---

## Handoff Notes

- **What was already fixed (do not redo):** assessment/result routes. `/assessment/` no longer 500s without migrations; `/result/<id>/` consumes `/api/v1/analysis/results/public/<id>/`; assess API returns 503 for an empty bank and 400 for bad answers; `assessment.js` sends `X-CSRFToken`. These changes are uncommitted on `dev`.
- **Root cause of "still placeholders":** the DB has no `core_*` tables, and the admin form is a preview shell. Seeding alone fixes the display; the API work is what makes edits persist.
- **Two placeholder sources must not be conflated:** `apps/core/content.py::SECTIONS` (public `/assessment/`) vs `apps/core/question_data.py::_QUESTIONS_STUB` (portal table). They intentionally differ and both are fallback-only.
- **Evidence from planning session:** rendering `/portal/admin/pertanyaan/` against the seeded `test_local.db` showed real "Durasi Tidur" rows but `data-submit-url=""`; `admin_questions.js:170`/`:224` are the preview-mode short-circuits.
- **Do not modify SAW services** (`apps/analysis/services/saw.py`, `scoring.py`, `decision.py`, `parameters.py`) except imports of constants (`RISK_FACTORS`, `SYMPTOMS`). Contract §1 says the DSS owner owns them.
- **`test_local.db` is tracked in git** and is modified by shell-based manual checks. Run `git checkout -- test_local.db` after manual checks unless you intend to commit it (the last session restored it).
- **NPM/Tailwind:** `npm install` was run in `theme/static_src` last session; `node_modules` is untracked. If it's missing, reinstall before building.
- **`AGENTS.md` is gitignored** but exists locally; follow its environment rules.
- **If you need to stop:** update this file (task checkboxes, Progress Log, Current Focus) before ending the session. This file at `docs/plans/IMPL_PLAN.md` is the single, canonical copy — do not fork it into another location.
