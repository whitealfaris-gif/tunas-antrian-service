import secrets

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TqBranch(models.Model):
    _name = "tq.branch"
    _description = "Cabang Bengkel"
    _order = "name"

    name = fields.Char(string="Nama Cabang", required=True)
    code = fields.Char(string="Kode", required=True, size=8)
    company_id = fields.Many2one(
        "res.company", string="Perusahaan", required=True,
        default=lambda self: self.env.company)
    closing_hour = fields.Float(
        string="Jam Tutup", default=17.0,
        help="Antrian yang masih menunggu pada jam ini ditandai No Show.")
    tolerance_days = fields.Integer(
        string="Toleransi Booking (hari)", default=2,
        help="0 = tanpa batas; 1-7 = batas selisih hari sebelum/sesudah reservasi.")
    max_call = fields.Integer(
        string="Maks. Panggil Ulang", default=3,
        help="Jumlah panggilan sebelum tiket dapat ditandai Tidak Hadir.")
    tv_token = fields.Char(
        string="Token Monitor TV", copy=False,
        default=lambda self: secrets.token_hex(16),
        help="Token 32 karakter untuk mengakses halaman /queue/tv.")
    timezone = fields.Char(
        string="Zona Waktu", default="Asia/Jakarta",
        help="Dipakai cron reset dan No Show.")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("code_uniq", "unique(code)", "Kode cabang harus unik."),
    ]

    @api.constrains("tolerance_days")
    def _check_tolerance(self):
        for rec in self:
            if rec.tolerance_days < 0 or rec.tolerance_days > 7:
                raise ValidationError("Toleransi booking harus 0 sampai 7 hari.")

    def action_regenerate_token(self):
        for rec in self:
            rec.tv_token = secrets.token_hex(16)

    def _local_now(self):
        """Waktu lokal cabang tanpa dependensi pytz."""
        self.ensure_one()
        return fields.Datetime.context_timestamp(self, fields.Datetime.now())
