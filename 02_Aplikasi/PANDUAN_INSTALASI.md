# Panduan Instalasi — Sistem Antrian Service Bengkel (Odoo 18)

Dokumen ini memandu pemasangan modul `tunas_queue` dari nol, baik dengan Docker
(disarankan untuk demo) maupun instalasi manual.

## 1. Prasyarat

- Odoo 18 (community atau enterprise)
- PostgreSQL 16
- Browser modern: Chrome/Edge/Firefox/Safari dua versi terakhir
- Untuk TV: layar 1920×1080 dengan speaker aktif

## 2. Instalasi dengan Docker (paling cepat)

```bash
cd 02_Aplikasi
docker compose up -d
```

Buka `http://localhost:8069`. Buat basis data baru bernama `tunas` (isi master password
sesuai konfigurasi container), lalu:

1. Aktifkan **Developer Mode** (Settings → Activate the developer mode).
2. Apps → Update Apps List.
3. Cari **Tunas Queue** → Install.

Modul akan memuat data contoh: cabang **Cilandak**, empat meja, dan satu Service Advisor
untuk pengguna `admin`.

## 3. Instalasi manual

1. Salin folder `addons/tunas_queue` ke direktori addons Odoo, misalnya
   `/opt/odoo/custom-addons/tunas_queue`.
2. Tambahkan direktori tersebut ke `addons_path` pada `odoo.conf`:
   ```ini
   addons_path = /usr/lib/python3/dist-packages/odoo/addons,/opt/odoo/custom-addons
   ```
3. Jalankan Odoo, buat basis data, lalu install modul seperti langkah Docker.

## 4. Konfigurasi awal

### 4.1 Cabang dan token TV

Menu **Antrian Service → Master → Cabang**. Periksa:

- **Jam Tutup** (default 17.00) — dasar cron No Show.
- **Toleransi Booking** (default 2 hari; 0 = tanpa batas).
- **Maks. Panggil Ulang** (default 3).
- **Token Monitor TV** — dipakai pada tautan TV. Tombol **Buat Token TV Baru** mencabut
  tautan lama.

### 4.2 Service Advisor

Menu **Antrian Service → Master → Service Advisor**. Tambahkan pengguna Odoo, cabang, meja
default, dan centang **Khusus Booking** bila SA hanya boleh memanggil Booking.

Pastikan pengguna memiliki grup:
- **Antrian / Security** untuk petugas check-in.
- **Antrian / Service Advisor** untuk SA.
- **Antrian / Admin Bengkel** untuk Kepala Bengkel.

Grup diatur pada Settings → Users → pilih pengguna → tab Access Rights.

### 4.3 Integrasi IDMS

Settings → Technical → Parameters → System Parameters:

| Key | Nilai |
|---|---|
| `tq.idms.mode` | `mock` (default) atau `live` |
| `tq.idms.base_url` | alamat API IDMS, tanpa garis miring akhir |
| `tq.idms.token` | token Bearer yang diberikan pemilik IDMS |
| `tq.idms.timeout` | batas waktu dalam detik (default 5) |

Pada mode `live`, kontrak yang dipakai adalah Bab 8 blueprint. Bila API belum tersedia,
biarkan `mock`; demo tetap berjalan penuh dan log integrasi tetap tercatat.

## 5. Tautan operasional

| Kanal | Tautan |
|---|---|
| Check-in Security | `/queue/security` |
| Dashboard SA | `/queue/sa` |
| Monitor TV | `/queue/tv?token=<token-cabang>` |
| Buka TV dari backend | Antrian Service → Monitor TV |

TV harus dibuka sekali dengan klik **Aktifkan Suara** agar browser mengizinkan audio.
Setelah itu halaman dapat di-refresh atau dijalankan dalam mode kiosk.

## 6. Alur demo 5 menit

1. Buka `/queue/security`, check-in `B 1234 XYZ` → tiket **B-001** (Booking).
2. Check-in `B 8891 KAA` → tiket **N-001** (Non-Booking).
3. Buka `/queue/tv?token=...`, klik **Aktifkan Suara**.
4. Buka `/queue/sa` sebagai admin/SA, tekan **Panggil Berikutnya** → B-001 dipanggil,
   TV menampilkan nomor dan memutar suara.
5. Tekan **Mulai Layani**, lalu **Selesai**; buka detail tiket untuk melihat waktu.
6. Untuk Retail, tandai lunas pada halaman Security lalu **Check Out** → status Gate Out.
7. Buka **Laporan** untuk melihat waktu tunggu dan waktu layanan per SA.

## 7. Cron

| Cron | Jadwal | Fungsi |
|---|---|---|
| No Show | setiap 10 menit | Menutup tiket menunggu/dipanggil setelah jam tutup |
| Tutup harian | 1 hari | Menutup tiket tertinggal pada pergantian hari |
| Outbox IDMS | 5 menit | Mengirim ulang Service Queue yang gagal |

Cron berjalan dengan pengguna `base.user_root`; pastikan zona waktu cabang benar.

## 8. Pemecahan masalah

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| Halaman TV menampilkan “token tidak valid” | Token diganti | Buka Monitor TV dari backend untuk tautan baru |
| Suara tidak keluar | Browser memblokir audio | Klik **Aktifkan Suara**; pastikan speaker aktif |
| SA tidak dapat memanggil | Belum terdaftar sebagai advisor | Tambahkan pada Master → Service Advisor |
| Check-in ditolak “sudah check-in” | Nomor polisi sama pada hari yang sama | Gunakan tiket yang ditampilkan; koreksi nopol bila salah |
| Service Queue gagal | Mode live, API mati | Cek Log Integrasi IDMS; outbox akan mengulang |
| TV tidak memperbarui | Jaringan terputus | Indikator “koneksi terputus” muncul; halaman mencoba lagi tiap 3 detik |

## 9. Uninstall

Melepas modul akan menghapus tabel antrian. Ekspor laporan terlebih dahulu bila data
diperlukan. Untuk lingkungan produksi, lakukan pencadangan basis data sebelum perubahan.
