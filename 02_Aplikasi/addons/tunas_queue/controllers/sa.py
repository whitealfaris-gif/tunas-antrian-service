from odoo import fields, http
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from .main import (current_branch, fail, json_response, parse_body, ticket_dict,
                   user_is_queue_admin)


class TqSaController(http.Controller):

    def _guard(self):
        user = request.env.user
        if not (user.has_group("tunas_queue.group_queue_sa") or user_is_queue_admin(user)):
            raise AccessError("Halaman ini hanya untuk Service Advisor atau Admin.")

    def _context(self):
        user = request.env.user
        branch = current_branch(user)
        advisor = request.env["tq.advisor"].search([
            ("user_id", "=", user.id), ("branch_id", "=", branch.id)], limit=1)
        return branch, advisor

    @http.route("/queue/sa", type="http", auth="user", csrf=False)
    def page(self, **kw):
        self._guard()
        branch, advisor = self._context()
        return request.render("tunas_queue.sa_page", {
            "branch": branch,
            "advisor": advisor,
            "user_name": request.env.user.name,
        })

    @http.route("/queue/sa/data", type="http", auth="user", csrf=False)
    def data(self, **kw):
        self._guard()
        branch, advisor = self._context()
        Ticket = request.env["tq.ticket"]
        today = fields.Date.context_today(Ticket)

        def count(domain):
            return Ticket.search_count([("branch_id", "=", branch.id), ("date", "=", today)] + domain)

        waiting = Ticket.search([
            ("branch_id", "=", branch.id), ("date", "=", today), ("state", "=", "waiting"),
        ], order="ticket_type asc, checkin_time asc", limit=8)
        mine = Ticket.search([
            ("branch_id", "=", branch.id), ("date", "=", today),
            ("advisor_id", "=", advisor.id if advisor else False),
            ("state", "in", ("called", "in_progress")),
        ], order="call_time desc", limit=5)
        recent = request.env["tq.call_log"].search([
            ("ticket_id.branch_id", "=", branch.id),
            ("ticket_id.date", "=", today),
        ], order="called_at desc", limit=6)
        advisors = request.env["tq.advisor"].search([
            ("branch_id", "=", branch.id), ("active", "=", True)])

        payload = {
            "ok": True,
            "branch": branch.name,
            "me": {"name": advisor.name if advisor else request.env.user.name,
                   "counter": advisor.counter_id.name if advisor and advisor.counter_id else "",
                   "booking_only": bool(advisor and advisor.booking_only),
                   "is_advisor": bool(advisor)},
            "kpi": {
                "waiting": count([("state", "=", "waiting")]),
                "booking": count([("state", "=", "waiting"), ("ticket_type", "=", "booking")]),
                "called": count([("state", "=", "called")]),
                "in_progress": count([("state", "=", "in_progress")]),
                "finished": count([("state", "=", "finished")]),
                "done_today": count([("state", "in", ("finished", "gate_out"))]),
            },
            "waiting": [ticket_dict(t) for t in waiting],
            "mine": [ticket_dict(t) for t in mine],
            "recent": [{"number": c.ticket_id.display_number,
                        "nopol": c.ticket_id.nopol,
                        "type": c.call_type,
                        "at": ticket_dict(c.ticket_id)["called_at"],
                        "advisor": c.advisor_id.name} for c in recent],
            "advisors": [{"id": a.id, "name": a.name, "booking_only": a.booking_only,
                          "counter": a.counter_id.name if a.counter_id else ""} for a in advisors],
        }
        if not mine:
            payload["next"] = ticket_dict(waiting[0]) if waiting else None
        else:
            payload["next"] = None
        return json_response(payload)

    @http.route("/queue/sa/action", type="http", auth="user", csrf=False, methods=["POST"])
    def action(self, **kw):
        self._guard()
        body = parse_body()
        action = body.get("action")
        branch, advisor = self._context()
        Ticket = request.env["tq.ticket"]
        try:
            if action == "call_next":
                ticket = Ticket.action_call_next(branch=branch, advisor=advisor)
                return json_response({"ok": True, "ticket": ticket_dict(ticket)})
            ticket = Ticket.browse(int(body.get("ticket_id") or 0)).exists()
            if not ticket:
                raise UserError("Tiket tidak ditemukan.")
            if action == "call":
                ticket.action_call(advisor=advisor)
            elif action == "repeat":
                ticket.action_repeat()
            elif action == "start":
                ticket.action_start()
            elif action == "finish":
                ticket.action_finish()
            elif action == "counter_call":
                ticket.action_counter_call()
            elif action == "no_show":
                ticket.action_no_show(body.get("reason"))
            elif action == "cancel":
                ticket.action_cancel(body.get("reason"))
            elif action == "transfer":
                target = request.env["tq.advisor"].browse(int(body.get("advisor_id") or 0)).exists()
                if not target or target.branch_id != branch:
                    raise UserError("Service Advisor tujuan tidak valid.")
                ticket.action_transfer(target, body.get("reason"))
            elif action == "gate_out":
                ticket.action_gate_out(paid=bool(body.get("paid")))
            else:
                raise UserError("Aksi tidak dikenal.")
        except Exception as exc:  # noqa: BLE001
            return fail(exc)
        return json_response({"ok": True, "ticket": ticket_dict(ticket)})
