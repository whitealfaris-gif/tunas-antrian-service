from odoo import fields, models


class TqAuditLog(models.Model):
    _name = "tq.audit_log"
    _description = "Audit Perubahan Tiket"
    _order = "changed_at desc, id desc"

    ticket_id = fields.Many2one("tq.ticket", string="Tiket", required=True, ondelete="cascade")
    field_name = fields.Char(string="Field", required=True)
    old_value = fields.Char(string="Nilai Lama")
    new_value = fields.Char(string="Nilai Baru")
    user_id = fields.Many2one("res.users", string="Oleh", default=lambda self: self.env.user)
    changed_at = fields.Datetime(string="Waktu", default=fields.Datetime.now, required=True)
    reason = fields.Char(string="Alasan")
