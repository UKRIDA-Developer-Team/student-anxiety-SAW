# Rancangan Penyesuaian SPK Kecemasan Siswa SMA (SAW + Data Mining Opsi B) pada Django

*Opsi B saja | Untuk agen coding | Penyesuaian pada proyek Django yang sudah ada | Versi 2.0*

Dokumen ini menjelaskan cara menambahkan data mining ke SAW yang sudah ada di proyek Django, khusus Opsi B: SAW hanya menilai 6 faktor risiko, sedangkan 3 gejala (`anxiety_score`, `burnout_score`, `stress_level`) dipakai untuk menurunkan bobot, validasi, dan status gejala. Fokusnya gambaran besar dan logika. Struktur API, endpoint, dan template tidak dirancang ulang: ikuti yang sudah ada di proyek.

> **Catatan implementasi (2026-12-03):** implementasi final memakai **7 faktor
> risiko** — `burnout_score` ikut dihitung di SAW sekaligus menjadi komponen
> status gejala S. Dokumen ini dipertahankan sebagai rancangan awal; lihat
> `CHANGELOG.md` dan `apps/analysis/README.md` untuk perilaku yang berlaku.
>
> **Pembaruan (2026-12-08):** refactor V-only menghapus S, override O1–O3, dan
> matriks V x S. V memakai **7 faktor risiko**; `stress_level` dihapus
> seluruhnya dan bukan faktor V maupun kriteria rekomendasi. Kategori
> diturunkan dari V saja, dan rekomendasi memakai peta per-kriteria. Rancangan
> di bawah adalah riwayat; lihat `CHANGELOG.md` untuk perilaku yang berlaku.

## 1. Alur besar

Sistem dibagi dua jalur yang dipisah tegas: jalur offline menghasilkan parameter, jalur online memakai parameter itu untuk menilai satu siswa.

**Jalur offline** (dijalankan berkala, bukan saat request):

1. Ambil data historis isian siswa dari database.
2. Bersihkan: duplikat, nilai mustahil, imputasi median.
3. Hitung bobot 6 faktor risiko terhadap `anxiety_score`, lalu gabungkan dengan bobot pakar.
4. Validasi: korelasi skor V dengan gejala pada data uji.
5. Simpan hasilnya sebagai satu versi parameter aktif di database.

**Jalur online** (per siswa, saat isian masuk):

1. Validasi 6 faktor dan 3 gejala dari input.
2. SAW: normalisasi, kalikan bobot aktif, jumlahkan menjadi V.
3. Hitung status gejala S dari 3 gejala.
4. Cek override keselamatan, lalu matriks V x S menentukan kategori.
5. Susun rekomendasi dari kategori dan faktor dominan, lalu simpan hasil.

Peta ke komponen Django (lokasi menyesuaikan struktur app yang sudah ada):

| Tanggung jawab | Lokasi | Catatan |
| --- | --- | --- |
| Parameter: bobot, ambang, versi | Model baru di app SPK | Satu versi aktif pada satu waktu |
| Preprocessing dan data mining | Modul `mining/` + management command | Dijalankan manual atau terjadwal |
| SAW | Modul SAW yang sudah ada | Diubah, tidak ditulis ulang |
| Gejala, keputusan, rekomendasi | Fungsi murni di `services` | Tanpa akses request atau ORM langsung |
| View, serializer, template | Yang sudah ada | Hanya menambah field keluaran |

## 2. Titik penyesuaian pada SAW yang ada

Agen membaca kode SAW yang ada lebih dulu, mencatat jawaban atas daftar periksa di bawah ke `docs/audit_saw.md`, lalu menyelesaikan tiap ketidaksesuaian dengan perubahan sekecil mungkin.

| Aspek | Yang diperiksa | Penyesuaian target Opsi B |
| --- | --- | --- |
| Kriteria | Apakah 9 kriteria masuk SAW | Hanya 6 faktor risiko. Tiga gejala dikeluarkan dari perhitungan V |
| Tipe kriteria | Di mana benefit/cost dikodekan | Tetap dari teori: study\_hours, financial\_stress, family\_expectation = benefit; academic\_performance, sleep\_hours, physical\_activity = cost. Data tidak mengubah arah |
| Normalisasi | Rumus yang dipakai (min/x, atau max sampel) | Rentang tetap: benefit (x - min) / (max - min), cost (max - x) / (max - min), hasil di-clip ke \[0, 1\] |
| Bobot | Hardcode atau input manual | Dibaca dari parameter aktif di database, jumlah = 1 |
| Ambang kategori | Tertanam di kode atau tidak | Dipindah ke parameter atau konfigurasi |
| Keluaran | Hanya skor atau ranking | Ditambah: V, nilai r per faktor, kontribusi, faktor dominan, S, kategori keputusan |
| Antarmuka fungsi | Signature dan pemanggilnya | Dipertahankan. Tambahan lewat argumen opsional atau fungsi pembungkus baru |

Aturan perubahan:

- Jangan mengubah signature publik yang dipakai view atau modul lain.
- Semua angka (bobot, ambang, rentang skala) berada di parameter atau konfigurasi, bukan di dalam kode.
- Setiap perubahan perilaku SAW dicatat di `CHANGELOG.md`, terutama perubahan rumus normalisasi karena mengubah skor lama.

## 3. Logika inti

Skala di bawah (anxiety 0 sampai 21, burnout 0 sampai 10, stress 1 sampai 10) adalah asumsi. Agen mencocokkannya dengan data Gform dan menyimpannya di konfigurasi.

**Bobot (offline).** Target regresi adalah `anxiety_score`, fitur adalah 6 faktor risiko yang sudah ternormalisasi. Koefisien terstandarisasi diubah menjadi bobot data, lalu digabung dengan bobot pakar:

```latex
w_i^{data} = \frac{|\beta_i|}{\sum_j |\beta_j|}

w_i = \alpha \, w_i^{data} + (1 - \alpha) \, w_i^{pakar}, \quad \sum_i w_i = 1
```

- α = 0,5 secara default. Jika jumlah data valid n < 100, α = 0,3. Jika n < 30, α = 0 (bobot pakar saja).
- Arah benefit/cost mengikuti teori. Jika tanda koefisien berlawanan, arah teori tetap dipakai, besaran |β| dikali 0,5 sebelum normalisasi, dan peringatan `DIRECTION_CONFLICT` dicatat.
- Korelasi Pearson dan Random Forest dihitung sebagai pembanding di laporan saja, tidak dipakai untuk bobot.
- Bobot pakar sementara (ganti dengan hasil AHP guru BK): study 0,12; academic 0,12; sleep 0,22; physical 0,12; financial 0,18; family 0,24.

**SAW (online).** Normalisasi rentang tetap, lalu penjumlahan berbobot:

```latex
r_i = \frac{x_i - min_i}{max_i - min_i} \;\text{(benefit)}, \qquad r_i = \frac{max_i - x_i}{max_i - min_i} \;\text{(cost)}, \qquad V = \sum_{i=1}^{6} w_i \, r_i
```

Kategori faktor risiko: V < 0,35 rendah; 0,35 sampai 0,60 sedang; V > 0,60 tinggi. Faktor dominan adalah faktor dengan r ≥ 0,70, diurutkan menurut kontribusi w × r, ambil 3 teratas.

**Status gejala.** Gejala tidak masuk SAW:

```latex
S = \frac{a + b + s}{3}, \quad a = \frac{anxiety}{21}, \; b = \frac{burnout}{10}, \; s = \frac{stress - 1}{9}
```

Gejala tinggi bila S ≥ 0,50. Semua nilai di-clip ke \[0, 1\] setelah normalisasi.

**Override keselamatan** dicek sebelum matriks. Satu saja terpenuhi, kategori langsung `TINDAK_LANJUT_SEGERA` dengan `override=true` dan alasannya:

- O1: `self_harm_flag` bernilai benar (jika kolom ada; jika tidak ada, lewati, jangan dianggap salah).
- O2: `anxiety_score` ≥ 15.
- O3: S ≥ 0,80.

**Matriks keputusan** (kategori V di baris, level S di kolom):

| Faktor risiko | Gejala rendah (S < 0,50) | Gejala tinggi (S ≥ 0,50) |
| --- | --- | --- |
| Tinggi (V > 0,60) | PENCEGAHAN\_AKTIF | TINDAK\_LANJUT\_SEGERA |
| Sedang (0,35 sampai 0,60) | PANTAU\_BERKALA | ASESMEN\_LANJUTAN |
| Rendah (V < 0,35) | PANTAU\_RUTIN | ASESMEN\_LANJUTAN |

Urutan keparahan untuk pengurutan daftar: TINDAK\_LANJUT\_SEGERA, ASESMEN\_LANJUTAN, PENCEGAHAN\_AKTIF, PANTAU\_BERKALA, PANTAU\_RUTIN. Dalam kategori yang sama, urutkan menurut S lalu V menurun.

## 4. Integrasi data mining di Django

Data mining berjalan di luar siklus request dan hanya meninggalkan satu keluaran: baris parameter baru di database. SAW tidak pernah memanggil modul mining.

**Model parameter (baru).** Satu tabel versi parameter, misalnya `ParameterSPK`, dengan kolom: versi, waktu dibuat, `is_active`, jumlah data, metode, α, bobot data, bobot pakar, bobot final, ambang, metrik validasi, dan peringatan (kolom JSON untuk yang berbentuk dict atau daftar). Hanya satu baris aktif. Mengaktifkan versi baru menonaktifkan yang lama dalam satu transaksi. Hasil penilaian menyimpan versi yang dipakai agar dapat ditelusuri.

**Management command** `train_spk`, dengan langkah berurutan:

1. Muat data historis lewat ORM ke DataFrame.
2. Preprocessing: buang duplikat, tandai nilai mustahil sebagai hilang, clip nilai di luar skala, imputasi median. Baris dengan lebih dari 2 faktor hilang dikeluarkan.
3. Hitung bobot data, gabungkan dengan bobot pakar sesuai α dan jumlah data.
4. Validasi: bagi data 70:30 dengan `random_state` tetap, hitung bobot di train, lalu korelasi Spearman antara V dan `anxiety_score` di test. Nilai < 0,30 atau p ≥ 0,05 menghasilkan peringatan `WEAK_VALIDITY`. Uji sensitivitas: geser tiap bobot ±10%, laporkan korelasi peringkat terendah (< 0,90 berarti sensitif).
5. Simpan sebagai versi baru dan cetak laporan. Versi baru tidak aktif kecuali dijalankan dengan `--activate`. Opsi lain: `--dry-run`.

**Pemakaian oleh SAW.** Satu fungsi pemuat parameter aktif (dengan cache yang dibuang saat versi baru diaktifkan) menyuplai bobot dan ambang ke fungsi SAW. Jika belum ada parameter aktif, pakai bobot pakar dari konfigurasi dan tandai hasil dengan peringatan `NO_ACTIVE_PARAMS`, bukan galat.

**Pemisahan kode.** Modul mining boleh memakai pandas, scikit-learn, atau statsmodels. Fungsi SAW, status gejala, keputusan, dan rekomendasi adalah fungsi murni yang menerima nilai dan dict parameter, sehingga dapat diuji tanpa database dan tanpa request.

**Penyimpanan hasil.** Tambahkan field atau tabel hasil untuk V, S, kategori, override beserta alasannya, faktor dominan, dan versi parameter, lewat migrasi baru. Kolom yang sudah ada tidak diubah.

**Klaster (opsional, kerjakan terakhir).** K-Means pada 6 faktor ternormalisasi ditambah 3 gejala, k dicoba 2 sampai 5, pilih silhouette tertinggi. Label klaster dibuat dari dua faktor tertinggi di sentroid. Dipakai hanya untuk rekap guru BK, tidak mengubah kategori. Jika silhouette < 0,25, klaster tidak dipakai.

**Ambang.** Command menghitung usulan ambang berbasis persentil sebagai informasi di laporan. Ambang di parameter tidak diubah otomatis.

## 5. Logika rekomendasi

Rekomendasi dibangun dari tabel aturan berupa data (kunci ke teks), bukan rangkaian if-else di kode. Tabel disimpan di konfigurasi atau model agar teks bisa diubah tanpa mengubah logika.

Urutan penyusunan:

1. Satu saran dari kategori keputusan.
2. Satu saran dari tiap faktor dominan (maksimal 3, urut kontribusi).
3. Saran klaster, hanya jika klaster aktif.
4. Gabungkan dan batasi 5 saran untuk siswa. Guru BK menerima daftar lengkap beserta skor.
5. Jika override O1 aktif, tambahkan pesan keselamatan tetap. Pesan ini tidak bisa dimatikan lewat konfigurasi.

| Kunci | Isi saran (ringkas) |
| --- | --- |
| TINDAK\_LANJUT\_SEGERA | Segera berkonsultasi dengan guru BK atau psikolog sekolah |
| ASESMEN\_LANJUTAN | Gejala menonjol meski faktor terukur tidak tinggi, bicarakan dengan guru BK untuk menggali penyebab lain |
| PENCEGAHAN\_AKTIF | Perbaiki faktor dominan sekarang, isi ulang skrining dalam 2 sampai 4 minggu |
| PANTAU\_BERKALA | Perhatikan faktor sedang, isi ulang skrining dalam 1 sampai 2 bulan |
| PANTAU\_RUTIN | Pertahankan kebiasaan, isi ulang skrining berkala |
| sleep\_hours | Tidur 7 sampai 9 jam dengan jadwal teratur |
| physical\_activity | Aktivitas fisik ringan 20 sampai 30 menit, beberapa kali seminggu |
| study\_hours\_per\_day | Pecah belajar menjadi sesi pendek dengan jeda |
| academic\_performance | Cari dukungan belajar dari guru mata pelajaran atau guru BK |
| financial\_stress | Tanyakan beasiswa atau bantuan biaya ke sekolah |
| family\_expectation | Komunikasikan beban dan harapan, guru BK dapat menjembatani |

Aturan keluaran: teks tidak memakai kata diagnosis atau label klinis, setiap hasil untuk siswa memuat disclaimer bahwa ini skrining awal, dan siswa melihat bahasa ramah sedangkan guru BK melihat kode kategori dan skor.

## 6. Pengujian dan kriteria selesai

Uji acuan memakai bobot tetap (disuntikkan langsung ke fungsi, bukan dari database): study 0,128; academic 0,103; sleep 0,231; physical 0,154; financial 0,179; family 0,205. Toleransi 0,005.

| Kasus | Faktor (study, academic, sleep, physical, financial, family) | Gejala (anxiety, burnout, stress) | V | S | Keputusan |
| --- | --- | --- | --- | --- | --- |
| A | 8, 72, 5, 1, 4, 5 | 14, 8, 8 | 0,750 | 0,748 | TINDAK\_LANJUT\_SEGERA |
| B | 4, 85, 8, 4, 2, 3 | 5, 3, 4 | 0,338 | 0,290 | PANTAU\_RUTIN |
| C | 10, 60, 4, 0, 5, 5 | 4, 2, 3 | 0,884 | 0,204 | PENCEGAHAN\_AKTIF |
| D | 4, 85, 8, 4, 2, 3 | 16, 3, 4 | 0,338 | tidak relevan | TINDAK\_LANJUT\_SEGERA (override O2) |

Pada kasus A, faktor dominan berurutan: family\_expectation, sleep\_hours, financial\_stress (physical\_activity ikut dominan tetapi di luar 3 teratas).

Daftar uji minimal:

1. Normalisasi benefit dan cost benar di nilai min, max, dan tengah, dan hasilnya di-clip ke \[0, 1\].
2. Jumlah bobot akhir = 1 (toleransi 1e-6), termasuk saat α turun karena n < 100 dan n < 30.
3. Konflik arah koefisien menghasilkan `DIRECTION_CONFLICT` dan arah teori tetap dipakai.
4. Setiap sel matriks keputusan tercapai oleh minimal satu uji, dan override O1, O2, O3 mengalahkan matriks.
5. `train_spk` deterministik: dua kali jalan pada data sama menghasilkan bobot identik.
6. Tanpa parameter aktif, SAW tetap jalan dengan bobot pakar dan peringatan `NO_ACTIVE_PARAMS`.
7. Pemanggil SAW lama (view, modul lain) tetap berfungsi tanpa perubahan.

Selesai bila semua uji lulus, tidak ada angka bobot atau ambang tertanam di kode, `CHANGELOG.md` mencatat perubahan pada SAW, dan laporan `train_spk` memuat perbandingan metode bobot, hasil validasi, dan usulan ambang.

## 7. Urutan kerja agen dan pertanyaan terbuka

Setiap langkah diselesaikan dan diuji sebelum lanjut. Di akhir tiap langkah, agen meringkas apa yang diubah dan apa yang diasumsikan.

1. **Audit:** baca kode SAW, model, dan data yang ada. Keluaran: `docs/audit_saw.md` dan `docs/data_profile.md` (nama kolom, skala aktual, nilai hilang).
2. **Parameter dan konfigurasi:** model `ParameterSPK` beserta migrasi, rentang skala, arah kriteria, bobot pakar sementara, ambang awal.
3. **Sesuaikan SAW:** 6 faktor, normalisasi rentang tetap, bobot dari parameter. Uji acuan A dan B lulus.
4. **Gejala, matriks, override, rekomendasi:** fungsi murni beserta uji acuan C dan D.
5. **Preprocessing dan `train_spk`:** bobot, validasi, laporan. Hasilkan parameter versi pertama.
6. **Sambungkan ke view atau serializer yang ada:** tambah field keluaran dan penyimpanan hasil, tanpa mengubah kontrak lama.
7. **Opsional:** klaster dan rekap guru BK.

Agen bertanya kepada pemilik proyek, bukan menebak, untuk hal berikut:

- Skala aktual tiap kolom, terutama `anxiety_score` (0 sampai 21 atau 1 sampai 10) dan satuan `physical_activity`.
- Apakah kolom `self_harm_flag` sudah ada atau perlu ditambah di form.
- Bobot pakar final hasil AHP bersama guru BK.
- Apakah ada label penilaian guru BK untuk validasi tambahan.
- Rumus normalisasi pada SAW yang ada, jika berbeda dari rentang tetap dan perubahan akan mengubah skor lama.
