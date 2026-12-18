# InfraNexia Area 1 Digital Portal

Portal Django responsif dengan PostgreSQL, halaman publik, dashboard admin ber-role, CMS, Birthday Corner, agenda, galeri, audit log dasar, import KPI CSV, dan TV mode. Bahasa antarmuka: Indonesia. Zona waktu: Asia/Jakarta.

## Menjalankan dengan PostgreSQL lokal

Untuk menjalankan dengan Docker, salin `.env.example` menjadi `.env`, ganti `DJANGO_SECRET_KEY` dan `POSTGRES_PASSWORD` dengan nilai acak, lalu jalankan `docker compose up --build`. Buat akun admin dengan `docker compose exec web python manage.py createsuperuser`.

Docker Compose menjalankan PostgreSQL 17 dan aplikasi Gunicorn. Port database hanya tersedia di jaringan privat Compose; port web lokal hanya terikat ke `127.0.0.1`. Volume database dipertahankan di antara restart.

### Tanpa Docker di macOS

Jika Docker belum tersedia, gunakan PostgreSQL lokal. Instal PostgreSQL 17 dengan `brew install postgresql@17`, lalu jalankan servicenya dengan `brew services start postgresql@17`. Siapkan Python dan dependensi portal:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Buat `.env` dari `.env.example` dan ganti nilai rahasia sebelum pemakaian. Untuk shell saat ini, muat variabel dan siapkan database:

```sh
set -a; source .env; set +a
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Buka `http://localhost:8000/`, lalu masuk melalui `/admin/login/`. Perintah `source .env` perlu dijalankan kembali pada setiap terminal baru sebelum perintah Django. SQLite hanya menjadi fallback pengembangan ketika `DJANGO_DEBUG=true`; konfigurasi produksi menolak startup tanpa `DATABASE_URL` dan `DJANGO_SECRET_KEY`.

## Akun dan role admin

Admin harus memakai akun individual dengan status `is_staff` dan grup berikut. Grup dibuat otomatis oleh migration:

- `Super Admin` — akses seluruh modul.
- `Performance Admin` — master KPI, import, dan publikasi dashboard.
- `News Admin` — berita dan pengumuman.
- `HR Admin` — master data karyawan, foto, dan Birthday Corner.
- `Gallery/Event Admin` — agenda, album, dan media galeri.

Superuser pertama dibuat dengan `createsuperuser`. Superuser dapat mengatur akun dan grup di `/django-admin/auth/user/`. Akun admin lain harus diberi `is_staff` dan grup yang sesuai.

## Import performance

Unduh template CSV dari halaman Performance Admin. Kolom wajib adalah `code,period,region,target,actual`; `period` menggunakan `YYYY-MM`; kolom `public_approved` opsional dan bernilai `true/false`. Maksimum ukuran file 2 MB dan 5.000 baris. Pratinjau menampilkan error per baris; jika ada error, sistem menolak seluruh import. Konfirmasi menyimpan seluruh baris dalam satu transaksi. KPI arah khusus tidak dihitung otomatis. Rumus, ambang status, agregasi, dan izin publikasi harus ditetapkan pemilik KPI.

## Perlindungan data dan konten

- Data performance publik harus disetujui pada indikator **dan** rekamannya.
- Data karyawan menjadi sumber otomatis Birthday Corner. Portal menyimpan bulan dan tanggal, bukan tahun lahir; NIK/nomor karyawan hanya untuk pengelolaan internal. Nama, regional, dan foto hanya ditampilkan kepada publik setelah persetujuan dicatat beserta referensinya.
- Draft dan jadwal publikasi berita tidak muncul sebelum tanggal terbit.
- URL gambar/media galeri harus HTTPS. Foto karyawan dapat diunggah dalam JPG, PNG, atau WebP sampai 5 MB; file disimpan di media lokal/volume `media_data`.
- Perubahan melalui portal admin dan import dicatat pada audit log. Audit log dibatasi untuk Super Admin.
- Nilai, berita, ulang tahun, agenda, dan foto demonstrasi dari prototipe awal tidak dimasukkan ke database.

## Catatan deployment

Compose ditujukan untuk pengembangan/UAT satu host. Sebelum akses eksternal, tetapkan secret, domain, HTTPS dan reverse proxy, pembatasan percobaan login, backup/restore media, retensi, monitoring, serta persetujuan IT/security dan pemilik data. Jangan sajikan folder media karyawan sebagai folder statis melalui reverse proxy; foto dilayani oleh endpoint yang memeriksa status publikasi. MFA, integrasi HR otomatis, workflow persetujuan berlapis, dan perencanaan playlist digital signage belum termasuk implementasi ini.

Bootstrap 5.3.9, Chart.js 4.6.1, Lucide 1.94.0, dan Inter 5.3.2 dipatok di `package-lock.json`; aset browser disalin ke `static/portal/vendor/` dan dilayani Django secara lokal. Akses internet tidak dibutuhkan saat portal dibuka.
