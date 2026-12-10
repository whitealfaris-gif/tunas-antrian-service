import logging
import uuid
import re
from datetime import datetime, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

DIGIT_WORDS = {
    "0": "nol", "1": "satu", "2": "dua", "3": "tiga", "4": "empat",
    "5": "lima", "6": "enam", "7": "tujuh", "8": "delapan", "9": "sembilan",
}
LETTER_WORDS = {c: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}


class TqTicket(models.Model):
    _name = "tq.ticket"
    _description = "Tiket Antrian Service"
    _order = "date desc, ticket_type, number"
    _rec_name = "display_number"

    display_number = fields.Char(string="Nomor Antrian", compute="_compute_display_number", store=True)
    branch_id = fields.Many2one("tq.branch", string="Cabang", required=True, ondelete="restrict", index=True)
    company_id = fields.Many2one(related="branch_id.company_id", store=True)
    date = fields.Date(string="Tanggal", required=True, default=fields.Date.context_today, index=True)
    ticket_type = fields.Selection([
        ("booking", "Booking"),
        ("non_booking", "Non-Booking"),
    ], string="Tipe", required=True, default="non_booking")
    number = fields.Integer(string="Nomor Urut", required=True)
    nopol = fields.Char(string="Nomor Polisi", required=True, index=True)
    customer_name = fields.Char(string="Nama Customer")
    customer_type = fields.Selection([
        ("retail", "Retail"),
        ("fleet", "Fleet"),
        ("new", "Customer Baru"),
    ], string="Tipe Customer", default="new", required=True)
    phone = fields.Char(string="Telepon")
    vehicle_model = fields.Char(string="Kendaraan")
    vin = fields.Char(string="VIN")
    booking_ref = fields.Char(string="No. Reservasi")
    scheduled_arrival = fields.Datetime(string="Jadwal Reservasi")
    last_pkb_date = fields.Date(string="PKB Terakhir")
    state = fields.Selection([
        ("waiting", "Menunggu"),
        ("called", "Dipanggil"),
        ("in_progress", "Dilayani"),
        ("finished", "Selesai"),
        ("gate_out", "Gate Out"),
        ("no_show", "No Show"),
        ("cancelled", "Batal"),
        ("not_served", "Tidak Terlayani"),
    ], string="Status", default="waiting", required=True, index=True)
    advisor_id = fields.Many2one("tq.advisor", string="Service Advisor", index=True)
    counter_id = fields.Many2one("tq.counter", string="Meja")
    checkin_time = fields.Datetime(string="Check In", default=fields.Datetime.now, required=True)
    call_time = fields.Datetime(string="Dipanggil")
    start_time = fields.Datetime(string="Mulai Layani")
    finish_time = fields.Datetime(string="Selesai")
    gateout_time = fields.Datetime(string="Gate Out")
    call_count = fields.Integer(string="Jumlah Panggilan", default=0)
    is_new_customer = fields.Boolean(string="Customer Baru")
    idms_state = fields.Selection([
        ("pending", "Menunggu"),
        ("synced", "Tersinkron"),
        ("failed", "Gagal"),
        ("unverified", "Belum Terverifikasi"),
    ], string="Sinkron IDMS", default="pending")
    idms_queue_id = fields.Char(string="ID Antrian IDMS")
    is_paid = fields.Boolean(string="Sudah Lunas")
    gate_pass_token = fields.Char(string="Token Gate Pass", copy=False,
        help="Token unik untuk URL QR gate pass Retail")
    idms_work_order_no = fields.Char(string="No. PKB IDMS",
        help="Nomor PKB/WO yang dibuat di IDMS saat penerimaan")
    note = fields.Text(string="Catatan")
    call_log_ids = fields.One2many("tq.call_log", "ticket_id", string="Panggilan")
    audit_ids = fields.One2many("tq.audit_log", "ticket_id", string="Audit")
    wait_minutes = fields.Float(
        string="Waktu Tunggu (menit)", compute="_compute_durations", store=True)
    service_minutes = fields.Float(
        string="Waktu Layanan (menit)", compute="_compute_durations", store=True)

    _sql_constraints = [
        ("number_uniq", "unique(branch_id, date, ticket_type, number)",
         "Nomor antrian sudah dipakai pada hari ini."),
    ]

    def init(self):
        """Indeks unik parsial: satu nopol satu tiket aktif per hari."""
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS tq_ticket_branch_date_nopol_uniq
            ON tq_ticket (branch_id, date, nopol)
            WHERE state <> 'cancelled'
        """)

    # ------------------------------------------------------------------ compute
    @api.depends("ticket_type", "number")
    def _compute_display_number(self):
        for rec in self:
            prefix = "B" if rec.ticket_type == "booking" else "N"
            rec.display_number = f"{prefix}-{rec.number:03d}"

    @api.depends("checkin_time", "call_time", "start_time", "finish_time")
    def _compute_durations(self):
        for rec in self:
            rec.wait_minutes = 0.0
            rec.service_minutes = 0.0
            if rec.checkin_time and rec.call_time:
                rec.wait_minutes = (rec.call_time - rec.checkin_time).total_seconds() / 60.0
            if rec.start_time and rec.finish_time:
                rec.service_minutes = (rec.finish_time - rec.start_time).total_seconds() / 60.0

    # ------------------------------------------------------------------ helpers
    @api.model
    def _normalize_nopol(self, nopol):
        raw = (nopol or "").upper()
        raw = re.sub(r"[^A-Z0-9 ]", " ", raw)
        return " ".join(raw.split())

    @api.model
    def _validate_nopol(self, nopol):
        if not re.match(r"^[A-Z]{1,2} \d{1,4}( [A-Z]{0,3})?$", nopol or ""):
            raise ValidationError(
                "Format nomor polisi tidak valid. Contoh yang benar: B 1234 XYZ.")

    @api.model
    def _digit_speech(self, text):
        return " ".join(DIGIT_WORDS.get(ch, ch) for ch in str(text))

    @api.model
    def _plate_speech(self, nopol):
        parts = []
        for token in (nopol or "").split():
            if token.isdigit():
                parts.append(self._digit_speech(token))
            else:
                parts.append(" ".join(token))
        return " ".join(parts)

    def _counter_speech(self, counter):
        if not counter:
            return "meja layanan"
        digits = re.findall(r"\d+", counter.name or "")
        if digits:
            return "Meja " + DIGIT_WORDS.get(digits[0], digits[0])
        return counter.name

    @api.model
    def _digit_words(self, number):
        return [DIGIT_WORDS[d] for d in str(number)]

    def _speech_text(self, kind="call"):
        self.ensure_one()
        # Soal contoh: "Nomor antrian B 1" / "B 3" - tanpa leading zero
        number_words = " ".join(self._digit_words(str(self.number)))
        prefix = "B" if self.ticket_type == "booking" else "N"
        nomor = f"{prefix} {number_words}"
        meja = self._counter_speech(self.counter_id)
        if kind == "counter":
            return f"Nomor antrian {nomor}, silakan menuju {meja} untuk pembayaran."
        plate = self._plate_speech(self.nopol)
        return f"Nomor antrian {nomor}, kendaraan {plate}, silakan menuju {meja}."

    @api.model
    def _branch_tz_now(self, branch):
        tz = pytz.timezone(branch.timezone or "Asia/Jakarta")
        return pytz.utc.localize(fields.Datetime.now()).astimezone(tz)

    @api.model
    def _next_number(self, branch, date, ticket_type):
        key = f"tq:{branch.id}:{date}:{ticket_type}"
        self.env.cr.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (key,))
        self.env.cr.execute(
            "SELECT COALESCE(MAX(number), 0) + 1 FROM tq_ticket "
            "WHERE branch_id = %s AND date = %s AND ticket_type = %s",
            (branch.id, date, ticket_type))
        return self.env.cr.fetchone()[0]

    def _audit(self, field_name, old, new, reason=None):
        self.ensure_one()
        self.env["tq.audit_log"].create({
            "ticket_id": self.id,
            "field_name": field_name,
            "old_value": False if old is None else str(old),
            "new_value": False if new is None else str(new),
            "reason": reason,
            "user_id": self.env.user.id,
        })

    @api.model
    def _advisor_for_user(self, user, branch):
        return self.env["tq.advisor"].search([
            ("user_id", "=", user.id), ("branch_id", "=", branch.id),
        ], limit=1)

    @api.model
    @api.model
    def _parse_scheduled(self, value):
        """Ubah tanggal jadwal IDMS menjadi datetime naive.

        API IDMS bisa mengirim format ISO dengan offset zona (mis. "+07:00"),
        sedangkan fields.Datetime.to_datetime() tidak menerimanya. Untuk keperluan
        toleransi booking cukup presisi sampai menit, jadi zona diabaikan."""
        if not value:
            return None
        if isinstance(value, datetime):
            return value
        text = str(value).strip().replace("T", " ")
        if "+" in text:  # buang offset zona, mis. "+07:00"
            text = text.split("+", 1)[0]
        if text.endswith("Z"):
            text = text[:-1]
        if "." in text:  # buang pecahan detik
            text = text.split(".", 1)[0]
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        _logger.warning("Format jadwal reservasi tidak dikenali: %s", value)
        return None

    def _pick_reservation(self, reservations, branch, date):
        """Pilih reservasi dalam toleransi; bila ganda, jam terdekat."""
        if not reservations:
            return None
        now = fields.Datetime.now()
        candidates = []
        for res in reservations:
            scheduled = res.get("scheduled_arrival")
            if not scheduled:
                continue
            dt = self._parse_scheduled(scheduled)
            if branch.tolerance_days == 0:
                in_range = True
            else:
                in_range = abs((dt.date() - date).days) <= branch.tolerance_days
            if in_range:
                candidates.append((abs((dt - now).total_seconds()), res))
        if not candidates:
            return None
        return min(candidates, key=lambda item: item[0])[1]

    # ------------------------------------------------------------------ create
    @api.model
    def create_from_checkin(self, nopol, branch=None, user=None):
        """Buat tiket dari check-in Security. Mengembalikan (ticket, created)."""
        user = user or self.env.user
        nopol = self._normalize_nopol(nopol)
        self._validate_nopol(nopol)
        branch = branch or self.env["tq.branch"].search(
            [("active", "=", True), ("company_id", "=", self.env.company.id)], limit=1)
        if not branch:
            raise UserError("Belum ada cabang aktif. Hubungi Admin.")
        today = fields.Date.context_today(self)
        existing = self.search([
            ("branch_id", "=", branch.id), ("date", "=", today),
            ("nopol", "=", nopol), ("state", "!=", "cancelled"),
        ], limit=1)
        if existing:
            return existing, False

        adapter = self.env["tq.idms.client"]
        result = adapter.inquiry(nopol, branch)
        reservation = self._pick_reservation(result.get("reservations"), branch, today)
        vehicle = (reservation or {}).get("vehicle") or result.get("vehicle") or {}
        customer = (reservation or {}).get("customer") or result.get("customer") or {}

        ticket_type = "booking" if reservation else "non_booking"
        if result.get("error") and not reservation:
            idms_state = "unverified"
        else:
            idms_state = "pending"

        customer_type = (customer.get("type") or "NEW").lower()
        if customer_type not in ("retail", "fleet", "new"):
            customer_type = "new"
        is_new = customer_type == "new" or not (vehicle or customer)

        vals = {
            "branch_id": branch.id,
            "date": today,
            "ticket_type": ticket_type,
            "number": self._next_number(branch, today, ticket_type),
            "nopol": nopol,
            "customer_name": customer.get("name"),
            "phone": customer.get("phone"),
            "customer_type": customer_type,
            "vehicle_model": " ".join(filter(None, [
                vehicle.get("brand"), vehicle.get("model"),
                str(vehicle.get("year") or "")])) or False,
            "vin": vehicle.get("vin"),
            "booking_ref": (reservation or {}).get("reservation_no"),
            "scheduled_arrival": self._parse_scheduled(
                (reservation or {}).get("scheduled_arrival")),
            "last_pkb_date": (result.get("work_order") or {}).get("pkb_date"),
            "is_new_customer": is_new,
            "idms_state": idms_state,
            "checkin_time": fields.Datetime.now(),
        }
        ticket = self.create(vals)
        adapter.enqueue_service_queue(ticket)
        return ticket, True

    # ------------------------------------------------------------------ lock
    def _lock_row(self):
        self.ensure_one()
        self.env.cr.execute(
            "SELECT state, advisor_id FROM tq_ticket WHERE id = %s FOR UPDATE",
            (self.id,))
        row = self.env.cr.fetchone()
        self.invalidate_recordset(["state", "advisor_id"])
        if not row:
            raise UserError("Tiket tidak ditemukan.")
        return row

    # ------------------------------------------------------------------ actions
    def action_call(self, advisor=None, counter=None):
        self.ensure_one()
        advisor = advisor or self._advisor_for_user(self.env.user, self.branch_id)
        if not advisor:
            raise UserError("Anda belum terdaftar sebagai Service Advisor pada cabang ini.")
        row = self._lock_row()
        state, advisor_id = row
        if state != "waiting":
            raise UserError("Tiket ini sudah dipanggil atau tidak lagi menunggu.")
        if advisor_id and advisor_id != advisor.id:
            raise UserError("Tiket ini sedang dipegang Service Advisor lain.")
        if advisor.booking_only and self.ticket_type != "booking":
            raise UserError("SA ini khusus Booking dan tidak dapat memanggil Non-Booking.")
        counter = counter or advisor.counter_id or self.env["tq.counter"].search(
            [("branch_id", "=", self.branch_id.id), ("active", "=", True)], limit=1)
        now = fields.Datetime.now()
        vals = {
            "state": "called",
            "advisor_id": advisor.id,
            "counter_id": counter.id if counter else False,
            "call_count": self.call_count + 1,
        }
        if not self.call_time:
            vals["call_time"] = now
        self.write(vals)
        self.env["tq.call_log"].create({
            "ticket_id": self.id,
            "advisor_id": advisor.id,
            "counter_id": counter.id if counter else False,
            "call_type": "first" if self.call_count == 1 else "repeat",
            "speech": self._speech_text(),
        })
        self.env["tq.idms.client"].enqueue_status(self)
        return True

    def action_repeat(self):
        self.ensure_one()
        self._lock_row()
        if self.state not in ("called", "in_progress"):
            raise UserError("Panggil ulang hanya untuk tiket yang sudah dipanggil.")
        self.call_count += 1
        self.env["tq.call_log"].create({
            "ticket_id": self.id,
            "advisor_id": self.advisor_id.id,
            "counter_id": self.counter_id.id,
            "call_type": "repeat",
            "speech": self._speech_text(),
        })
        return True

    @api.model
    def action_call_next(self, branch=None, advisor=None):
        user = self.env.user
        branch = branch or self.env["tq.branch"].search(
            [("active", "=", True), ("company_id", "=", self.env.company.id)], limit=1)
        advisor = advisor or self._advisor_for_user(user, branch)
        if not branch or not advisor:
            raise UserError("Cabang atau Service Advisor tidak ditemukan.")
        booking_only = "AND ticket_type = 'booking'" if advisor.booking_only else ""
        self.env.cr.execute(f"""
            SELECT id FROM tq_ticket
            WHERE branch_id = %s AND state = 'waiting' {booking_only}
            ORDER BY ticket_type ASC, checkin_time ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED
        """, (branch.id,))
        row = self.env.cr.fetchone()
        if not row:
            raise UserError("Tidak ada antrian menunggu.")
        ticket = self.browse(row[0])
        ticket.action_call(advisor=advisor)
        return ticket

    def action_start(self):
        self.ensure_one()
        self._lock_row()
        if self.state != "called":
            raise UserError("Tiket harus berstatus Dipanggil untuk mulai dilayani.")
        # Soal langkah 10: Mulai Layani → pembuatan PKB di IDMS
        wo_result = self.env["tq.idms.client"].create_work_order(self)
        wo_no = (wo_result or {}).get("work_order_no")
        self.write({
            "state": "in_progress",
            "start_time": fields.Datetime.now(),
            "idms_work_order_no": wo_no or self.idms_work_order_no,
        })
        self.env["tq.idms.client"].enqueue_status(self)
        return True

    def action_finish(self):
        self.ensure_one()
        self._lock_row()
        if self.state != "in_progress":
            raise UserError("Tiket harus berstatus Dilayani untuk diselesaikan.")
        self.write({
            "state": "finished",
            "finish_time": fields.Datetime.now(),
            "gate_pass_token": uuid.uuid4().hex if self.customer_type == "retail" else False,
        })
        self.env["tq.idms.client"].enqueue_status(self)
        return True

    def action_counter_call(self):
        self.ensure_one()
        if self.state != "finished":
            raise UserError("Counter Call hanya untuk tiket yang sudah selesai.")
        self.env["tq.call_log"].create({
            "ticket_id": self.id,
            "advisor_id": self.advisor_id.id,
            "counter_id": self.counter_id.id,
            "call_type": "counter",
            "speech": self._speech_text(kind="counter"),
        })
        return True

    def action_no_show(self, reason=None):
        self.ensure_one()
        self._lock_row()
        if self.state not in ("waiting", "called"):
            raise UserError("Hanya tiket menunggu/dipanggil yang dapat ditandai tidak hadir.")
        self.write({"state": "no_show", "note": reason or self.note})
        self.env["tq.idms.client"].enqueue_status(self)
        return True

    def action_cancel(self, reason=None):
        self.ensure_one()
        self._lock_row()
        if self.state not in ("waiting", "called"):
            raise UserError("Tiket ini tidak dapat dibatalkan.")
        if not reason:
            raise UserError("Alasan pembatalan wajib diisi.")
        self.write({"state": "cancelled", "note": reason})
        self._audit("state", "waiting/called", "cancelled", reason)
        return True

    def action_transfer(self, advisor, reason=None):
        self.ensure_one()
        self._lock_row()
        if self.state not in ("called", "in_progress"):
            raise UserError("Transfer hanya untuk tiket yang sedang dipanggil/dilayani.")
        old = self.advisor_id
        self.write({
            "advisor_id": advisor.id,
            "counter_id": advisor.counter_id.id or self.counter_id.id,
        })
        self.env["tq.call_log"].create({
            "ticket_id": self.id,
            "advisor_id": advisor.id,
            "counter_id": advisor.counter_id.id or self.counter_id.id,
            "call_type": "transfer",
            "speech": False,
        })
        self._audit("advisor_id", old.name if old else "", advisor.name, reason)
        return True

    def action_gate_out(self, paid=False):
        self.ensure_one()
        self._lock_row()
        if self.state != "finished":
            raise UserError("Kendaraan hanya dapat keluar setelah layanan selesai.")
        if self.customer_type == "retail" and not (paid or self.is_paid):
            raise UserError("Customer Retail wajib lunas sebelum Gate Out.")
        self.write({
            "state": "gate_out",
            "gateout_time": fields.Datetime.now(),
            "is_paid": paid or self.is_paid,
        })
        self.env["tq.idms.client"].enqueue_status(self)
        return True

    def action_edit_nopol(self, nopol, reason=None):
        self.ensure_one()
        self._lock_row()
        if self.state != "waiting":
            raise UserError("Nomor polisi hanya dapat dikoreksi sebelum dipanggil.")
        new = self._normalize_nopol(nopol)
        self._validate_nopol(new)
        old = self.nopol
        self.write({"nopol": new})
        self._audit("nopol", old, new, reason or "Koreksi Security")
        return True

    # ------------------------------------------------------------------ cron
    @api.model
    def _cron_no_show(self):
        today = fields.Date.context_today(self)
        for branch in self.env["tq.branch"].search([("active", "=", True)]):
            now_local = self._branch_tz_now(branch)
            if now_local.hour + now_local.minute / 60.0 < branch.closing_hour:
                continue
            tickets = self.search([
                ("branch_id", "=", branch.id), ("date", "=", today),
                ("state", "in", ("waiting", "called")),
            ])
            for ticket in tickets:
                ticket.write({"state": "no_show", "note": "Otomatis: jam tutup bengkel."})
        return True

    @api.model
    def _cron_daily_reset(self):
        today = fields.Date.context_today(self)
        tickets = self.search([
            ("date", "<", today), ("state", "in", ("waiting", "called")),
        ])
        for ticket in tickets:
            ticket.write({"state": "not_served", "note": "Ditutup pada pergantian hari."})
        return True

    @api.model
    def _cron_process_outbox(self):
        logs = self.env["tq.idms_log"].search([
            ("sync_state", "=", "pending"),
            ("next_attempt", "<=", fields.Datetime.now()),
        ], limit=50, order="next_attempt")
        adapter = self.env["tq.idms.client"]
        for log in logs:
            adapter.process_log(log)
        return True
