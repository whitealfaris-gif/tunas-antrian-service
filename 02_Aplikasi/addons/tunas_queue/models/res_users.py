from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    tq_branch_ids = fields.Many2many(
        "tq.branch", string="Cabang Antrian",
        compute="_compute_tq_branch_ids")

    @api.depends("name")
    def _compute_tq_branch_ids(self):
        Advisor = self.env["tq.advisor"]
        for user in self:
            user.tq_branch_ids = Advisor.search(
                [("user_id", "=", user.id), ("active", "=", True)]).mapped("branch_id")
