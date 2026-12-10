# Tunas Queue — Sistem Antrian Service Bengkel (Odoo 18)

Modul antrian untuk bengkel Tunas: check-in Security, penomoran Booking/Non-Booking,
pemanggilan Service Advisor, monitor TV bersuara, integrasi IDMS, gate out, dan laporan KPI.

## Fitur

- **Check-in Security** di `/queue/security` (web responsif, tanpa aplikasi native).
- **Nomor harian** `B-001` (Booking) dan `N-001` (Non-Booking), counter terpisah, reset 00.00.
- **Prioritas Booking** dan SA bertanda *Khusus Booking*.
- **Pemanggilan** dengan penguncian baris: satu tiket hanya dipegang satu SA.
- **Monitor TV** di `/queue/tv?token=...` — dua panel, nomor besar, suara Bahasa Indonesia
  (Web Speech API, teks dari server: nomor + nopol + meja).
- **Integrasi IDMS** melalui adapter `tq.idms.client`:
  - `GET /idms/api/v1/reservations`
  - `GET /idms/api/v1/vehicles/{nopol}/last-work-order`
  - `POST /idms/api/v1/service-queue`
  - Mode `mock` (default) dan `live`, timeout 5 detik, outbox dengan retry.
- **Gate out** Retail (wajib lunas) dan Fleet (boleh tanpa lunas).
- **Laporan** pivot/graph waktu tunggu dan waktu layanan per SA.
- **Cron**: No Show 17.00, tutup tiket pergantian hari, proses outbox.

## Instalasi cepat

1. Salin folder `tunas_queue` ke `addons_path` Odoo 18.
2. Perbarui daftar aplikasi, cari **Tunas Queue**, lalu **Install**.
3. Buka **Antrian Service → Master → Cabang**, periksa token TV.
4. Tambahkan Service Advisor pada **Master → Service Advisor** (pengguna Odoo harus punya grup
   *Antrian / Service Advisor*).
5. Buka:
   - Security: `http://localhost:8069/queue/security`
   - SA: `http://localhost:8069/queue/sa`
   - TV: `http://localhost:8069/queue/tv?token=<token-cabang>`

## Konfigurasi IDMS

`Settings → Technical → Parameters → System Parameters`:

| Key | Nilai |
|---|---|
| `tq.idms.mode` | `mock` atau `live` |
| `tq.idms.base_url` | `https://idms.example.co.id` |
| `tq.idms.token` | token Bearer |
| `tq.idms.timeout` | `5` (detik) |

Pada mode `mock`, data contoh deterministik tersedia untuk nopol:
`B 1234 XYZ` (Booking), `B 5566 ABD` (Booking Fleet), `B 8891 KAA` (Non-Booking),
`B 7777 NEW` (Customer Baru).

## Hak akses

| Grup | Hak |
|---|---|
| Antrian / Security | Check-in, koreksi nopol sebelum dipanggil, check-out |
| Antrian / Service Advisor | Panggil, layani, selesai, tidak hadir, transfer, Counter Call |
| Antrian / Admin Bengkel | Master, pengaturan, laporan, log integrasi |

## Uji

```bash
odoo -d tunas --test-enable --stop-after-init -i tunas_queue
```

Uji unit mencakup normalisasi nopol, penomoran, duplikat, customer baru, locking panggilan,
teks suara, dan toleransi booking.

## Batasan

- API IDMS produksi belum tersedia; mode `mock` dipakai untuk demo.
- Pembayaran dan pemindaian QR kamera tidak termasuk; gate out diverifikasi lewat input nopol
  dan konfirmasi lunas.
- Halaman Security/SA adalah web responsif, bukan aplikasi native. Mockup mobile disertakan
  pada paket administrasi.

## Lisensi

LGPL-3.
