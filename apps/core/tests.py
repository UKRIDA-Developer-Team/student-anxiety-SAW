import json
import uuid
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse

PASSWORD = "rahasia-kuat-123"

# WhiteNoise memakai manifest yang hanya dibuat oleh collectstatic.
# Di test, pakai storage biasa agar {% static %} tidak error.
TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def _buat_user(username, email, is_staff):
    return get_user_model().objects.create_user(
        username=username, email=email, password=PASSWORD, is_staff=is_staff,
    )


@override_settings(STORAGES=TEST_STORAGES)
class AdminLoginTests(TestCase):
    def setUp(self):
        self.admin = _buat_user("admin", "admin@turudulu.id", is_staff=True)
        self.siswa = _buat_user("siswa", "siswa@turudulu.id", is_staff=False)
        self.url = reverse("core:admin_login")
        self.dashboard = reverse("core:admin_dashboard")

    def test_halaman_login_tampil(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Admin Login")
        self.assertContains(res, "Masuk ke Dashboard Admin")

    def test_login_admin_dengan_email_berhasil(self):
        res = self.client.post(self.url, {"identifier": "admin@turudulu.id", "password": PASSWORD})
        self.assertRedirects(res, self.dashboard, fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)

    def test_login_admin_dengan_username_berhasil(self):
        res = self.client.post(self.url, {"identifier": "admin", "password": PASSWORD})
        self.assertRedirects(res, self.dashboard, fetch_redirect_response=False)

    def test_kata_sandi_salah_ditolak(self):
        res = self.client.post(self.url, {"identifier": "admin", "password": "salah"})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "kata sandi salah")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_non_admin_ditolak(self):
        res = self.client.post(self.url, {"identifier": "siswa", "password": PASSWORD})
        self.assertContains(res, "tidak memiliki akses administrator")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_next_eksternal_diabaikan(self):
        res = self.client.post(self.url, {
            "identifier": "admin", "password": PASSWORD, "next": "https://evil.example",
        })
        self.assertRedirects(res, self.dashboard, fetch_redirect_response=False)

    def test_admin_yang_sudah_login_tetap_melihat_halaman_login(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Admin Login")


@override_settings(STORAGES=TEST_STORAGES)
class AdminDashboardTests(TestCase):
    def setUp(self):
        self.admin = _buat_user("admin", "admin@turudulu.id", is_staff=True)
        self.siswa = _buat_user("siswa", "siswa@turudulu.id", is_staff=False)
        self.url = reverse("core:admin_dashboard")

    def test_tamu_diarahkan_ke_login(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("core:admin_login"), res["Location"])

    def test_non_admin_diarahkan_ke_login(self):
        self.client.force_login(self.siswa)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 302)

    def test_admin_melihat_dashboard(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Ringkasan Evaluasi")
        self.assertContains(res, "Aktivitas Responden Terbaru")

    def test_filter_dan_pagination(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"klasifikasi": "kurang_baik", "page": 2, "range": 30})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context["klasifikasi"], "kurang_baik")
        self.assertEqual(res.context["range"], 30)

    def test_range_tidak_valid_jatuh_ke_default(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"range": 999})
        self.assertEqual(res.context["range"], 7)

    def test_logout_memakai_post(self):
        self.client.force_login(self.admin)
        res = self.client.post(reverse("core:admin_logout"))
        self.assertRedirects(res, reverse("core:admin_login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)


@override_settings(STORAGES=TEST_STORAGES)
class AdminQuestionsTests(TestCase):
    def setUp(self):
        self.admin = _buat_user("admin", "admin@turudulu.id", is_staff=True)
        self.url = reverse("core:admin_questions")

    def test_tamu_diarahkan_ke_login(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("core:admin_login"), res["Location"])

    def test_admin_melihat_daftar_pertanyaan(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Manajemen Pertanyaan Kuesioner")
        self.assertContains(res, "Durasi Tidur")

    def test_admin_empty_state_tanpa_pertanyaan(self):
        from apps.core.models import Question, QuestionOption, QuestionSection

        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Tidak ada pertanyaan.")
        self.assertNotContains(res, "Berapa rata-rata durasi tidur Anda setiap malam?")

    def test_pagination_halaman_kedua(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"page": 2})
        self.assertEqual(res.status_code, 200)
    
    def test_modal_tambah_dan_edit_tersedia(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="question-modal"')
        self.assertContains(res, 'id="question-form"')
        self.assertContains(res, 'id="questions-data"')
        section_vals = [o["value"] for o in res.context["section_options"]]
        self.assertTrue(any("section_01" in str(v) or "Durasi" in str(v) for v in section_vals))

    def test_modal_hapus_tersedia(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="question-delete-modal"')
        self.assertContains(res, "Konfirmasi Hapus Pertanyaan")
        self.assertContains(res, "Ya, Hapus Permanen")

    def test_dropdown_tipe_kriteria_tersedia(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="question-type"')
        self.assertContains(res, 'value="factor"')
        self.assertContains(res, 'value="symptom"')

@override_settings(STORAGES=TEST_STORAGES)
class AdminFeedbackTests(TestCase):
    def setUp(self):
        self.admin = _buat_user("admin", "admin@turudulu.id", is_staff=True)
        self.url = reverse("core:admin_feedback")

    def test_tamu_diarahkan_ke_login(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("core:admin_login"), res["Location"])

    def test_halaman_menampilkan_daftar(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Feedback &amp; Umpan Balik Pengguna")
        self.assertContains(res, "Budu Santoso")
        self.assertContains(res, "Responden Anonim")
        self.assertEqual(res.context["total_masuk"], 428)

    def test_filter_kategori(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"kategori": "bug"})
        self.assertGreater(res.context["total_hasil"], 0)
        self.assertTrue(all(f["kategori"] == "bug" for f in res.context["page_obj"]))

    def test_pencarian_tanpa_hasil(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"q": "zzzz-tidak-ada"})
        self.assertEqual(res.context["total_hasil"], 0)
        self.assertContains(res, "Tidak ada feedback yang cocok")

    def test_filter_kepuasan_tidak_valid_diabaikan(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"kepuasan": "xxx"})
        self.assertEqual(res.context["total_hasil"], 428)

    def test_pagination_halaman_kedua(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"page": 2, "kategori": "saran"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context["page_obj"].number, 2)


@override_settings(STORAGES=TEST_STORAGES)
class AssessmentRouteTests(TestCase):
    """Rute asesmen tidak boleh bergantung pada skema DB yang belum dimigrasi."""

    def test_halaman_asesmen_empty_state_tanpa_pertanyaan(self):
        from apps.core.models import Question, QuestionOption, QuestionSection
        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        res = self.client.get(reverse("core:assessment"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Kuesioner Asesmen Kecemasan")
        self.assertContains(res, "Belum ada pertanyaan aktif")
        self.assertNotContains(res, "Pertanyaan placeholder")
        self.assertEqual(res.context["submit_url"], "/api/v1/analysis/assess/")

    def test_halaman_asesmen_menampilkan_pertanyaan_seed_dari_db(self):
        from apps.core.models import Question

        self.assertGreater(Question.objects.filter(is_active=True).count(), 0)
        res = self.client.get(reverse("core:assessment"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Berapa rata-rata durasi tidur Anda setiap malam?")
        self.assertContains(res, "&lt; 5 jam")
        self.assertNotContains(res, "Pertanyaan placeholder")
        self.assertNotContains(res, "Opsi A")

    def test_halaman_asesmen_tetap_tampil_saat_tabel_belum_ada(self):
        from apps.core.models import QuestionSection

        with mock.patch.object(
            QuestionSection.objects,
            "filter",
            side_effect=DatabaseError("relation does not exist"),
        ):
            res = self.client.get(reverse("core:assessment"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Kuesioner Asesmen Kecemasan")

    def test_halaman_asesmen_memakai_pertanyaan_dari_db(self):
        from apps.core.models import Question, QuestionOption, QuestionSection

        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        section = QuestionSection.objects.create(code="sec-db", title="Bagian DB")
        question = Question.objects.create(
            section=section, code="qdb01", text="Pertanyaan dari DB?", factor_key="sleep_hours",
        )
        QuestionOption.objects.create(question=question, code="A", label="Opsi dari DB", value=1)

        res = self.client.get(reverse("core:assessment"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Pertanyaan dari DB?")
        self.assertContains(res, "Opsi dari DB")

    def test_halaman_hasil_memakai_endpoint_hasil_publik(self):
        run_id = uuid.uuid4()
        res = self.client.get(reverse("core:result_detail", args=[run_id]))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.context["results_url"],
            f"/api/v1/analysis/results/public/{run_id}/",
        )
        self.assertNotIn("run_url", res.context)


@override_settings(STORAGES=TEST_STORAGES)
class AssessmentApiTests(TestCase):
    url = reverse("analysis-api:assess")

    def _post(self, answers):
        return self.client.post(
            self.url,
            data=json.dumps({"answers": answers}),
            content_type="application/json",
        )

    def test_menolak_asesmen_tanpa_bank_pertanyaan(self):
        from apps.core.models import Question, QuestionOption, QuestionSection
        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        res = self._post({"q01": 3})
        self.assertEqual(res.status_code, 503)

    def test_menolak_jawaban_tidak_dikenal(self):
        from apps.core.models import Question, QuestionOption, QuestionSection

        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        section = QuestionSection.objects.create(code="sec-api", title="Bagian API")
        Question.objects.create(
            section=section, code="qapi01", text="Jam tidur?", factor_key="sleep_hours",
        )

        res = self._post({"kode-lain": 3})
        self.assertEqual(res.status_code, 400)

    def test_asesmen_lengkap_tersimpan_di_sesi(self):
        from apps.core.models import Question, QuestionOption, QuestionSection

        QuestionOption.objects.all().delete()
        Question.objects.all().delete()
        QuestionSection.objects.all().delete()
        section = QuestionSection.objects.create(code="sec-api", title="Bagian API")
        q1 = Question.objects.create(
            section=section, code="qapi01", text="Jam tidur?", factor_key="sleep_hours",
        )
        q2 = Question.objects.create(
            section=section, code="qapi02", text="Skor cemas?", factor_key="anxiety",
            question_type=Question.QuestionType.SYMPTOM,
        )
        QuestionOption.objects.create(question=q1, code="A", label="x", value=1)
        QuestionOption.objects.create(question=q2, code="A", label="y", value=1)

        res = self._post({"qapi01": 8, "qapi02": 5})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("run_id", body)
        self.assertGreater(body["V"], 0)
        self.assertGreater(body["symptom_scores"]["anxiety"], 0)

        result = self.client.get(
            reverse("analysis-api:public-result", args=[body["run_id"]])
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["run_id"], body["run_id"])
        self.assertIn("category_label", result.json())

    def test_hasil_publik_tidak_ada_mengembalikan_404(self):
        res = self.client.get(
            reverse("analysis-api:public-result", args=[uuid.uuid4()])
        )
        self.assertEqual(res.status_code, 404)
