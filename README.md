# Hasil Test Kandidat Tunas — Sistem Antrian Service Bengkel

Penyusun: Lioni
Tanggal: 9 Desember 2026
Tautan kirim: lioni@msbu.co.id · cc novitrianti@msbu.co.id

Saya mengerjakan **kedua jalur** yang diminta soal: **Developer** (backend Odoo 18 + dashboard TV)
dan **System Analyst** (backend + dashboard TV + mockup mobile).

## Isi paket

```
01_Dokumen/
  Blueprint_Sistem_Antrian_Service_Bengkel.docx   (43 halaman, 15 bab, daftar isi bernomor halaman)
  Blueprint_Sistem_Antrian_Service_Bengkel.pdf
  Matriks_Uji.xlsx                                (34 skenario: 17 alur + 11 edge E1-E11 + 6 NFR)
  Matriks_Uji.pdf
  gambar/    8 diagram (arsitektur, alur check-in, alur layanan, siklus status,
             ERD, use case, sequence IDMS, Gantt 3 hari)
  mockup/    9 mockup (M1-M3 mobile Security, M4-M5 monitor TV keadaan menunggu &
             memanggil, M6-M7 dashboard & detail SA, M8 master admin, M9 laporan)

02_Aplikasi/
  addons/tunas_queue/       modul Odoo 18
  PANDUAN_INSTALASI.md      langkah pemasangan + demo 5 menit + pemecahan masalah
  README_tunas_queue.md     ringkasan fitur, konfigurasi IDMS, hak akses, uji
  docker-compose.yml        Odoo 18 + PostgreSQL 16

03_Bukti_Uji/
  BUKTI_E2E.txt             hasil alur end-to-end di Odoo 18 sungguhan
  BUKTI_DATABASE.json       status modul & isi tabel pada basis data uji
```

## Ringkasan sistem

- **Check-in Security** di `/queue/security` (web responsif, tanpa aplikasi native).
- Penomoran **B-001** (Booking) dan **N-001** (Non-Booking), counter terpisah, reset 00.00,
  aman untuk check-in bersamaan (kunci advisory + unique index).
- Penentuan Booking dari IDMS Reservation dengan toleransi 0-7 hari; bila kosong, tarik
  Vehicle Information / Work Order terakhir; customer baru tetap dapat nomor Non-Booking.
- **Dashboard SA** di `/queue/sa`: Panggil Berikutnya (prioritas Booking), panggil ulang,
  mulai layani, selesai, counter call, tidak hadir, transfer.
- **Dashboard antrian di layar TV (nilai plus soal)** di `/queue/tv?token=...`:
  nomor yang dipanggil ditampilkan sangat besar, dua panel terpisah BOOKING (kuning) dan
  NON-BOOKING (biru) dengan jumlah penunggu, jam, ticker informasi, dan indikator suara.
  Halaman melakukan polling sehingga berubah otomatis setiap kali SA menekan "Panggil";
  suara Bahasa Indonesia memakai Web Speech API (teks dari server). Rancangan visualnya
  ada pada mockup M4 (keadaan menunggu) dan M9 (keadaan memanggil).
- **Gate out**: Retail wajib lunas, Fleet boleh tanpa lunas.
- **Integrasi IDMS** lewat adapter `tq.idms.client`: mode `mock` (default) dan `live`,
  timeout 5 detik, outbox dengan retry, log integrasi.
- **Laporan** waktu tunggu & waktu layanan per SA (pivot + grafik).
- **Cron**: No Show 17.00, tutup tiket pergantian hari, proses outbox.

## Pemenuhan tugas

| Tugas | Status | Bukti |
|---|---|---|
| Developer: backend Odoo min 14 | Odoo **18.0** | `tunas_queue` terpasang (BUKTI_DATABASE.json) |
| Developer: dashboard antrian di layar TV (nilai plus) | Ada | halaman `/queue/tv`, mockup M4 |
| System Analyst: backend + dashboard TV | Ada | blueprint Bab 4, 7, 10 |
| System Analyst: mockup mobile | Ada | M1-M3 (PNG, SVG sumber) |
| Administrasi sebelum aplikasi (blueprint dll) | Didahulukan | blueprint + matriks uji |

## Bukti aplikasi berjalan

Modul diuji pada **Odoo 18.0** dengan **PostgreSQL 16.2** di lingkungan pengembangan.
Odoo 18 dipasang sungguhan (bukan diperkirakan) dan `tunas_queue` diinstal dari salinan
modul yang persis ada dalam paket ini.

**Uji unit modul:** 9 tes, **0 gagal, 0 error** (normalisasi & validasi nopol, check-in
Booking, tolak duplikat, customer baru, penomoran berurutan, locking panggilan, teks suara
Bahasa Indonesia, toleransi booking). Rincian pada `03_Bukti_Uji/BUKTI_UNIT_TEST.json`.

**Alur end-to-end lewat HTTP** (rincian pada `03_Bukti_Uji/BUKTI_E2E.txt`, status basis data
pada `BUKTI_DATABASE.json`):

1. Check-in `B 1234 XYZ` → tiket **B-001**, tipe Booking, data reservasi & kendaraan terisi.
2. Check-in `B 8891 KAA` → tiket **N-001**, Non-Booking dengan data WO terakhir.
3. Check-in `B 7777 NEW` → tiket **N-002**, penanda **Customer Baru**.
4. Check-in ulang `B 1234 XYZ` → ditolak, sistem menampilkan tiket B-001 yang sudah ada.
5. **Panggil Berikutnya** → B-001 dipanggil dan otomatis ter-assign ke **Meja 2**, status
   Dipanggil, antrean suara terisi teks `id-ID`:
   "Nomor antrian B nol nol satu, kendaraan B satu dua tiga empat X Y Z, silakan menuju Meja dua."
6. Mulai layani → Selesai → Counter Call (status berubah bertahap, waktu terekam).
7. Gate out Retail **tanpa** konfirmasi lunas → **ditolak** ("Customer Retail wajib lunas
   sebelum Gate Out"); setelah lunas → **Gate Out** berhasil.
8. Monitor TV memuat antrian Non-Booking, jumlah booking/non-booking, dan antrean pengumuman.

**Catatan jujur tentang pelari uji penuh Odoo:** saat pelari `--test-enable` dijalankan penuh
(1390 tes seluruh modul Odoo), ada 25 kegagalan yang **seluruhnya berasal dari modul bawaan
Odoo** — uji PDF & laporan membutuhkan `wkhtmltopdf` yang tidak tersedia, dan uji
`test_configmanager` terpengaruh opsi baris perintah khusus. **Tidak ada satu pun kegagalan
pada `tunas_queue`.** Daftar lengkapnya saya sertakan agar penilaian transparan. Setelah
revisi QA, uji modul menjadi 12 tes (ditambah uji QR Retail, QR Fleet, dan pembuatan PKB)
dan tetap 0 gagal.

**Batas lingkup yang saya nyatakan jujur:** pembayaran dan pemindaian QR kamera tidak termasuk
lingkup (gate out diverifikasi lewat input nomor polisi dan konfirmasi lunas). Halaman mobile
adalah web responsif, bukan aplikasi native; mockup mobile diserahkan sebagai rancangan sesuai
tugas System Analyst.

## Pemeriksaan ulang terhadap soal (revisi QA)

Setelah memeriksa ulang dokumen soal Tunas — termasuk flow diagram pada dokumen tersebut — saya
menemukan tiga titik yang sebelumnya belum sepenuhnya selaras, lalu **mengimplementasikannya
sungguhan** (bukan hanya melonggarkan klaim dokumen):

1. **QR gate pass Retail.** Soal menegaskan Retail wajib lunas dan memindai QR gate pass.
   Kini tiket Retail yang selesai otomatis memperoleh token gate pass, sistem menghasilkan
   gambar QR dari token tersebut, dan halaman gate pass + halaman verifikasi tersedia
   (`/queue/security/gate-pass`, `/queue/security/gate-pass-qr/<token>`, `/queue/gate/<token>`).
   Bukti: gambar QR valid 1012 byte, halaman gate pass HTTP 200 dengan elemen QR, halaman
   verifikasi menampilkan "Gate pass valid".

2. **Pembuatan PKB di IDMS saat Mulai Layani.** Soal langkah 10 menetapkan penerimaan kendaraan
   mencakup pembuatan PKB di IDMS. Kini adapter `tq.idms.client.create_work_order` dipanggil pada
   aksi Mulai Layani; mode `mock` menghasilkan nomor PKB tiruan (`WO-MOCK-0010`) dan mode `live`
   memanggil `POST /idms/api/v1/work-orders`. Nomornya tersimpan pada tiket.

3. **Format suara nomor.** Soal memberi contoh "Nomor antrian B 1" / "B 3" (tanpa angka nol di
   depan). Saya menyesuaikan format suara agar sesuai: B-001 diucapkan "B satu". Bukti pada TV:
   "Nomor antrian B satu, kendaraan B satu dua tiga empat X Y Z, silakan menuju Meja dua."

## Uji integrasi dengan server IDMS tiruan (mode live)

Karena API IDMS belum tersedia, integrasi diuji dengan **server IDMS tiruan** yang meniru
kontrak API pada Bab 8 (Reservation, Vehicle/WO, Work Order, Service Queue POST/PATCH).
Modul dijalankan dalam **mode live** (`tq.idms.mode=live`) mengarah ke server tiruan itu,
bukan mode mock — sehingga jalur kode HTTP nyata ikut teruji.

Hasil: **9 dari 9 pemeriksaan lulus** (rincian pada `03_Bukti_Uji/BUKTI_UJI_LIVE.txt`):

- A1 Check-in Booking: inquiry reservasi live mengembalikan data customer & kendaraan
- B1 Panggil Berikutnya (Meja 2)
- B2 Mulai Layani: pembuatan PKB/WO live berhasil (`WO-LIVE-1001`)
- B3 Selesai, B4 Gate out Retail lunas
- C1 Customer tidak dikenal → Non-Booking Customer Baru
- D1 **IDMS mati**: antrian tetap terbit lokal (Edge case E7)
- E1 **IDMS HTTP 500**: antrian tetap terbit, ditandai belum terverifikasi
- F1 **Token salah**: tetap dibuat lokal, tidak crash

**Bug nyata yang ditemukan dan diperbaiki oleh uji ini.** API IDMS bisa mengirim jadwal
reservasi dalam format ISO 8601 dengan offset zona (`2026-12-10T10:30:00+07:00`), sedangkan
`fields.Datetime.to_datetime()` Odoo **tidak menerima** format itu. Tanpa uji live, cacat ini
tidak akan terlihat. Perbaikannya: helper `_parse_scheduled()` yang menangani offset zona,
huruf `Z`, dan pecahan detik; ditambah uji unit khusus. Total uji unit kini **13, 0 gagal**.

Server tiruan dan skrip ujinya dilampirkan pada `03_Bukti_Uji/` untuk dapat diulang.

## Catatan tentang IDMS

API IDMS produksi belum tersedia, jadi integrasi memakai adapter `tq.idms.client` mode `mock`.
Kontrak yang dipakai (Reservation inquiry, Vehicle/Work Order, pembuatan PKB/WO, Service Queue
POST dan PATCH) ditetapkan pada Bab 8 blueprint. Konversi ke API sebenarnya hanya mengisi
`tq.idms.mode=live`, `tq.idms.base_url`, dan `tq.idms.token` pada parameter sistem.

## Cara mengaktifkan IDMS live

API IDMS produksi belum tersedia untuk kandidat, tetapi modul **sudah siap live**. Tidak ada
satu baris kode yang perlu diubah. Cukup isi 4 parameter sistem di Odoo
(Settings -> Technical -> System Parameters):

| Key | Isi |
|-----|-----|
| `tq.idms.mode` | `live` |
| `tq.idms.base_url` | alamat dasar API IDMS |
| `tq.idms.token` | token / API key dari Tim IDMS Tunas |
| `tq.idms.timeout` | batas waktu dalam detik (default 5) |

Panduan lengkap, daftar kontrak API yang dipakai, dan daftar pertanyaan yang perlu
dikonfirmasi ke Tim IDMS ada pada `02_Aplikasi/CARA_AKTIFKAN_IDMS_LIVE.md`.

Mengapa mode mock dipakai sekarang: IDMS adalah sistem internal Tunas, dan soal Tunas
sendiri mencatat bahwa API IDMS belum tersedia untuk kandidat. Adapter dirancang agar
penggantian ini hanya soal konfigurasi. Kalau API gagal, antrian tetap berjalan lokal dan
pengiriman diulang otomatis (Edge case E7).

## Cara cepat mencoba

```bash
cd 02_Aplikasi
docker compose up -d          # Odoo 18 + PostgreSQL 16
```

Buka `http://localhost:8069`, buat basis data, aktifkan mode pengembang, perbarui daftar
aplikasi, instal **Tunas Queue**, lalu ikuti `PANDUAN_INSTALASI.md` bagian "Alur demo 5 menit".
