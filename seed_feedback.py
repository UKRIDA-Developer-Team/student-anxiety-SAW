from apps.core.models import Feedback
from datetime import datetime

# Add dummy data
Feedback.objects.all().delete()
Feedback.objects.create(name='Budu Santoso', email='budu.santoso@email.com', category='pengalaman', satisfaction='ideal', status=None, message='Interface sangat nyaman di mata, warna hijaunya menenangkan sebelum tidur. Hasil evaluasi PSQI sangat akurat dengan apa yang saya rasakan seminggu terakhir.', created_at=datetime(2024,10,24,10,15))
Feedback.objects.create(name=None, email=None, category='akurasi', satisfaction='puas', status=None, message='Rekomendasi higiene tidurnya sangat praktis. Mungkin bisa ditambahkan opsi ekspor laporan ke PDF langsung dari halaman hasil asesmen agar bisa dicetak.', created_at=datetime(2024,10,24,8,30))
Feedback.objects.create(name='Siti Rahmawati', email='siti.rahma@gmail.com', category='saran', satisfaction='sangat', status=None, message='Tolong buatkan alarm pengingat jam tidur malam dan tracker jadwal bangun pagi terintegrasi kalender HP! Aplikasinya sangat menyejukkan digunakan.', created_at=datetime(2024,10,23,21,40))
Feedback.objects.create(name='Hendra Wijaya', email='hendra.w@corp.id', category='bug', satisfaction=None, status='tim_teknis', message='Saat submit kuesioner dengan koneksi agak lambat sempat loading berputar lama di tombol kirim tanpa notifikasi timeout. Mohon perbaikan optimasi jaringan.', created_at=datetime(2024,10,23,16,10))
Feedback.objects.create(name='Dian Kusuma', email='dian.k@outlook.com', category='pengalaman', satisfaction='puas', status=None, message='Kuesionernya simpel dan hanya butuh 1-2 menit sesuai estimasi. Sangat membantu mahasiswa yang sering insomnia untuk mengetahui pola istirahat mingguan.', created_at=datetime(2024,10,22,19,25))
print('done')
