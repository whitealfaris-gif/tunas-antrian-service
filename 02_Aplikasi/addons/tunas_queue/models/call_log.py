from odoo import fields, models


class TqCallLog(models.Model):
    _name = "tq.call_log"
    _description = "Riwayat Panggilan Antrian"
    _order = "called_at desc, id desc"

    ticket_id = fields.Many2one("tq.ticket", string="Tiket", required=True, ondelete="cascade")
    advisor_id = fields.Many2one("tq.advisor", string="Service Advisor", ondelete="set null")
    counter_id = fields.Many2one("tq.counter", string="Meja", ondelete="set null")
    call_type = fields.Selection([
        ("first", "Panggilan Pertama"),
        ("repeat", "Panggil Ulang"),
        ("counter", "Counter Call"),
        ("transfer", "Transfer SA"),
    ], string="Jenis", required=True, default="first")
    called_at = fields.Datetime(string="Waktu", default=fields.Datetime.now, required=True)
    speech = fields.Text(string="Teks Suara")
    announced = fields.Boolean(string="Sudah Diputar", default=False)
    announced_at = fields.Datetime(string="Waktu Diputar")
