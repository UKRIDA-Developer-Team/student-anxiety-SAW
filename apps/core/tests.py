import json
import uuid
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.core import dashboard_data as dd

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

    @override_settings(DEBUG=True)
    def test_script_dashboard_memakai_cache_buster_saat_debug(self):
        """Di DEBUG nama file tidak ber-hash, jadi URL diberi versi mtime."""
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertRegex(
            res.content.decode(),
            r"/static/js/admin_dashboard\.js\?v=\d+",
        )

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

    # ------------------------------------------------------------------
    # Grafik "Tren Pengisian Kuesioner": jumlah pengisian per hari dari DB.
    # ------------------------------------------------------------------
    def test_tren_jumlah_per_hari_dari_db(self):
        from apps.analysis.models import AssessmentResult

        self._buat_respons()
        self._buat_respons()
        # Satu respons digeser ke 3 hari lalu (created_at auto_now_add → update).
        geser = self._buat_respons()
        AssessmentResult.objects.filter(pk=geser.pk).update(
            created_at=timezone.now() - timedelta(days=3)
        )

        trend = dd.get_trend(7, timezone.localdate())
        self.assertEqual(trend["values"][-1], 2)
        self.assertEqual(trend["values"][3], 1)
        self.assertEqual(sum(trend["values"]), 3)
        self.assertEqual(trend["peak_index"], 6)
        self.assertEqual(trend["summary"]["hari_aktif"], "2 / 7 hari")

    def test_tren_tanpa_data_tetap_kosong(self):
        trend = dd.get_trend(7, timezone.localdate())
        self.assertEqual(trend["values"], [0] * 7)
        self.assertEqual(trend["summary"]["rata_rata"], "0 sesi")
        self.assertEqual(trend["summary"]["hari_aktif"], "0 / 7 hari")

    def test_dashboard_tidak_lagi_menampilkan_conversion_rate(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, "Hari Aktif")
        self.assertNotContains(res, "Conversion Rate")
        self.assertNotContains(res, "94,2%")

    # ------------------------------------------------------------------
    # Tabel "Aktivitas Responden Terbaru": sumber DB (AssessmentResult),
    # kolom ID tanpa nama, aksi popup Detail Evaluasi.
    # ------------------------------------------------------------------
    def _buat_respons(self, **overrides):
        from apps.analysis.models import AssessmentResult

        data = {
            "inputs": {"q-sleep": 3, "q-anxiety": 2},
            "factors": {"sleep_hours": 3},
            "symptoms": {"anxiety_score": 2},
            "V": 0.6,
            "S": 0.4,
            "factor_scores": {"sleep_hours": 0.75, "study_hours": 0.5},
            "factor_contributions": {"sleep_hours": 0.3, "study_hours": 0.1},
            "dominant_factors": [{"factor": "sleep_hours", "r": 0.75, "contribution": 0.3}],
            "decision_category": "TINDAK_LANJUT_SEGERA",
            "recommendations": [{"type": "category", "priority": 1, "text": "Isi ulang skrining"}],
        }
        data.update(overrides)
        return AssessmentResult.objects.create(**data)

    def test_tabel_menampilkan_detail_evaluasi_tanpa_intervensi_pasien(self):
        self._buat_respons()
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Detail Evaluasi")
        self.assertNotContains(res, "Intervensi Pasien")

    def test_tabel_baris_berasal_dari_db(self):
        ar = self._buat_respons()
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, str(ar.pk)[:8].upper())
        self.assertContains(res, "Skor: 2 / 21")

    def test_tabel_kolom_tanpa_nama_responden(self):
        self._buat_respons()
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertNotContains(res, "Dimas Wahyudi")  # baris stub statis
        self.assertNotContains(res, "ID / Responden")
        self.assertNotContains(res, "Thn")

    def test_popup_detail_endpoint_mengembalikan_jawaban_peringkat_rekomendasi(self):
        from apps.core.models import Question, QuestionOption, QuestionSection

        section = QuestionSection.objects.create(code="sec-q", title="Durasi Tidur", order=1)
        question = Question.objects.create(
            section=section, code="q-sleep", text="Berapa lama Anda tidur?", order=1
        )
        QuestionOption.objects.create(question=question, code="A", label="Tidur cepat", value=3)

        ar = self._buat_respons()
        self.client.force_login(self.admin)
        res = self.client.get(reverse("core:admin_response_detail", args=[ar.pk]))
        self.assertEqual(res.status_code, 200)

        data = res.json()
        self.assertEqual(data["resp_id"], f"RESP-{str(ar.pk)[:8].upper()}")
        self.assertEqual(data["skor"], 2)
        self.assertEqual(data["max_skor"], 21)
        self.assertEqual(data["kategori"]["kode"], "kurang_baik")

        # Skor tiap pertanyaan digabung bank pertanyaan
        jawaban = {item["pertanyaan"]: item for item in data["jawaban"]}
        self.assertIn("Berapa lama Anda tidur?", jawaban)
        self.assertEqual(jawaban["Berapa lama Anda tidur?"]["jawaban"], "Tidur cepat")
        self.assertEqual(jawaban["Berapa lama Anda tidur?"]["bobot"], 3)

        # Peringkat faktor: urut kontribusi menurun
        self.assertEqual(data["peringkat"][0]["peringkat"], 1)
        self.assertEqual(data["peringkat"][0]["faktor"], "Durasi Tidur")
        self.assertEqual(data["peringkat"][0]["kontribusi"], 0.3)

        self.assertEqual(data["rekomendasi"][0]["teks"], "Isi ulang skrining")

    def test_popup_detail_only_exposes_override_reason_for_legacy_rows(self):
        legacy = self._buat_respons(
            S=0.4, override=True, override_reason="O1"
        )
        self.client.force_login(self.admin)

        data = self.client.get(
            reverse("core:admin_response_detail", args=[legacy.pk])
        ).json()

        self.assertEqual(data["override_reason"], "O1")
        self.assertNotIn("S", data)
        self.assertNotIn("override", data)

        current = self._buat_respons(override=None, override_reason=None)
        data = self.client.get(
            reverse("core:admin_response_detail", args=[current.pk])
        ).json()

        self.assertEqual(data["override_reason"], "")

    def test_popup_detail_endpoint_butuh_admin(self):
        ar = self._buat_respons()
        res = self.client.get(reverse("core:admin_response_detail", args=[ar.pk]))
        self.assertEqual(res.status_code, 302)  # diarahkan ke login admin

    def test_popup_detail_endpoint_tidak_ditemukan(self):
        self.client.force_login(self.admin)
        res = self.client.get(
            reverse("core:admin_response_detail", args=["00000000-0000-0000-0000-000000000000"])
        )
        self.assertEqual(res.status_code, 404)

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
    """Halaman review feedback membaca langsung dari tabel core.Feedback."""

    def setUp(self):
        self.admin = _buat_user("admin", "admin@turudulu.id", is_staff=True)
        self.url = reverse("core:admin_feedback")
        from django.utils import timezone

        from apps.core.models import Feedback

        # 6 saran (2 halaman), 2 bug, 1 pengalaman bernama, 1 anonim.
        rows = [
            {"name": "Budu Santoso", "email": "budu.santoso@email.com",
             "category": "pengalaman", "satisfaction": "sangat",
             "message": "Interface nyaman di mata."},
            {"name": None, "email": None,
             "category": "pengalaman", "satisfaction": "puas",
             "message": "Kuesioner simpel."},
        ] + [
            {"name": f"Sarah {i}", "email": f"sarah{i}@x.id",
             "category": "saran", "satisfaction": "cukup",
             "message": f"Saran fitur {i}."}
            for i in range(6)
        ] + [
            {"name": f"Bug Reporter {i}", "email": f"bug{i}@x.id",
             "category": "bug", "satisfaction": "kurang",
             "message": f"Kendala teknis {i}."}
            for i in range(2)
        ]
        for i, row in enumerate(rows):
            Feedback.objects.create(
                created_at=timezone.now() - timezone.timedelta(minutes=100 - i),
                **row,
            )
        self.total = len(rows)

    def test_tamu_diarahkan_ke_login(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("core:admin_login"), res["Location"])

    def test_halaman_menampilkan_daftar(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Feedback &amp; Umpan Balik Pengguna")
        # Halaman pertama berisi 5 feedback terbaru.
        self.assertContains(res, "Sarah 5")
        self.assertContains(res, "Bug Reporter 1")
        self.assertEqual(res.context["total_masuk"], self.total)

    def test_indeks_kepuasan_dihitung_dari_db(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        # (sangat 5 + puas 4 + cukup 3*6 + kurang 2*2) / 10 = 3.1
        self.assertEqual(res.context["indeks_kepuasan"], 3.1)

    def test_filter_kategori(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"kategori": "bug"})
        self.assertEqual(res.context["total_hasil"], 2)
        self.assertTrue(all(f["kategori"] == "bug" for f in res.context["items"]))

    def test_pencarian_tanpa_hasil(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"q": "zzzz-tidak-ada"})
        self.assertEqual(res.context["total_hasil"], 0)
        self.assertContains(res, "Tidak ada feedback yang cocok")

    def test_filter_kepuasan_tidak_valid_diabaikan(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url, {"kepuasan": "xxx"})
        self.assertEqual(res.context["total_hasil"], self.total)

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
