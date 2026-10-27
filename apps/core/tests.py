from django.contrib.auth import get_user_model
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
        self.assertIn("Section 01", [o["value"] for o in res.context["section_options"]])

    def test_modal_hapus_tersedia(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="question-delete-modal"')
        self.assertContains(res, "Konfirmasi Hapus Pertanyaan")
        self.assertContains(res, "Ya, Hapus Permanen")

    def test_dropdown_tipe_kriteria_tersedia(self):
        self.client.force_login(self.admin)
        res = self.client.get(self.url)
        self.assertContains(res, 'id="question-tipe"')
        self.assertContains(res, 'value="benefit"')
        self.assertContains(res, 'value="cost"')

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