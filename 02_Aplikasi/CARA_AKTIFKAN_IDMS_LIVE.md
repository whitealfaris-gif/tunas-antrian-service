# Cara Menyalakan Integrasi IDMS Live

Mode `mock` dipakai saat pengembangan/demo. Untuk produksi, cukup ubah parameter sistem
di Odoo. Tidak perlu mengubah satu baris kode.

## Parameter yang perlu diisi

Settings -> Technical -> System Parameters:

| Key | Isi |
|-----|-----|
| `tq.idms.mode` | `live` |
| `tq.idms.base_url` | Alamat dasar API IDMS, mis. `https://idms.tunas.co.id` |
| `tq.idms.token` | Token Bearer / API key dari Tim IDMS Tunas |
| `tq.idms.timeout` | Batas waktu dalam detik (default `5`) |

Setelah diisi, integrasi otomatis pindah dari mock ke API sungguhan.

## Kontrak API yang dipakai modul

Modul `tq.idms.client` memanggil endpoint berikut (Bab 8 blueprint):

| Fungsi | Method & endpoint | Dipakai saat |
|--------|-------------------|--------------|
| Inquiry reservasi | `GET /idms/api/v1/reservations?plate={nopol}` | Check In |
| Vehicle Information / Work Order terakhir | `GET /idms/api/v1/vehicles/{nopol}/last-work-order` | Non-Booking (fallback) |
| Buat PKB/WO | `POST /idms/api/v1/work-orders` | Mulai Layani |
| Kirim antrian | `POST /idms/api/v1/service-queue` | Setelah nomor dibuat |
| Update status antrian | `PATCH /idms/api/v1/service-queue/{id}` | Saat dipanggil / status berubah |

Header: `Authorization: Bearer <tq.idms.token>`

## Yang perlu dikonfirmasi ke Tim IDMS Tunas

Sebelum live, minta Tim IDMS mengonfirmasi hal-hal ini (kalau berbeda, cukup ubah di adapter):

1. Format respons `Reservation` (nama field: `scheduled_arrival`, `customer`, `vehicle`).
2. Format `Vehicle Information / Work Order` terakhir (kolom PKB, tipe customer).
3. Payload `Service Queue` (apakah PATCH status didukung, atau hanya POST).
4. Autentikasi: Bearer token, API key, atau OAuth2.

## Kalau respons API berbeda dari asumsi

Adapter punya pemisahan lapisan yang rapi:
- `inquiry()` -> menormalkan hasil menjadi `reservations[]`, `vehicle`, `customer`, `work_order`
- `_normalize_reservation()`, `_normalize_vehicle()`, `_normalize_customer()` -> penyesuai field
- `enqueue_service_queue()`, `enqueue_status()`, `create_work_order()` -> kirim ke IDMS

Jadi kalau struktur respons IDMS ternyata lain, hanya fungsi penormalan di atas yang diubah.
Alur antrian, laporan, dan tampilan tidak tersentuh.

## Outbox: pengaman kalau API gagal

Setiap kirim ke IDMS dicatat di `tq.idms_log`. Kalau API gagal (timeout, 500), tiket **tetap
dibuat lokal** dan baris log berstatus `failed`. Cron `_cron_process_outbox` mengulang
pengiriman otomatis. Jadi check-in tidak pernah terhenti karena IDMS mati (Edge case E7).
