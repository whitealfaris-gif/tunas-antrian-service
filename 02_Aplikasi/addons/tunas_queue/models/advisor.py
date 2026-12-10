from odoo import fields, models


class TqAdvisor(models.Model):
    _name = "tq.advisor"
    _description = "Service Advisor"
    _order = "branch_id, name"

    name = fields.Char(related="user_id.name", store=True, readonly=True)
    user_id = fields.Many2one("res.users", string="Pengguna", required=True, ondelete="restrict")
    branch_id = fields.Many2one("tq.branch", string="Cabang", required=True, ondelete="restrict")
    counter_id = fields.Many2one("tq.counter", string="Meja Default", ondelete="set null")
    booking_only = fields.Boolean(
        string="Khusus Booking",
        help="Jika aktif, SA hanya dapat memanggil antrian Booking.")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("user_uniq", "unique(user_id, branch_id)", "SA sudah terdaftar pada cabang ini."),
    ]
