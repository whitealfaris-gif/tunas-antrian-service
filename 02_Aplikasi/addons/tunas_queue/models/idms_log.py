from odoo import fields, models


class TqIdmsLog(models.Model):
    _name = "tq.idms_log"
    _description = "Log Integrasi IDMS"
    _order = "create_date desc, id desc"

    ticket_id = fields.Many2one("tq.ticket", string="Tiket", ondelete="set null")
    endpoint = fields.Char(string="Endpoint", required=True)
    method = fields.Char(string="Metode", default="GET")
    request = fields.Text(string="Permintaan")
    response = fields.Text(string="Respons")
    http_status = fields.Integer(string="Status HTTP")
    duration_ms = fields.Integer(string="Durasi (ms)")
    sync_state = fields.Selection([
        ("pending", "Menunggu"),
        ("sent", "Terkirim"),
        ("failed", "Gagal"),
    ], string="Status Sinkron", default="pending", required=True)
    attempts = fields.Integer(default=0)
    next_attempt = fields.Datetime(string="Coba Berikutnya", default=fields.Datetime.now)
    error = fields.Text(string="Kesalahan")
    idms_queue_id = fields.Char(string="ID Antrian IDMS")
