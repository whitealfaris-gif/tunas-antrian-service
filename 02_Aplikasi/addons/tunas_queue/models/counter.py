from odoo import fields, models


class TqCounter(models.Model):
    _name = "tq.counter"
    _description = "Meja / Counter Service"
    _order = "branch_id, code"

    name = fields.Char(string="Nama Meja", required=True)
    code = fields.Char(string="Kode", required=True, size=8)
    branch_id = fields.Many2one("tq.branch", string="Cabang", required=True, ondelete="restrict")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("branch_code_uniq", "unique(branch_id, code)", "Kode meja harus unik per cabang."),
    ]
