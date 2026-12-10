import pytz
from odoo import fields, http
from odoo.http import request

from .main import json_response, parse_body, fmt_local, json


class TqTvController(http.Controller):

    def _branch(self, token):
        if not token:
            return request.env["tq.branch"].sudo().browse()
        return request.env["tq.branch"].sudo().search([
            ("tv_token", "=", token), ("active", "=", True)], limit=1)

    @http.route("/queue/tv", type="http", auth="public", csrf=False)
    def page(self, token=None, **kw):
        branch = self._branch(token)
        if not branch:
            return request.render("tunas_queue.tv_invalid", {})
        return request.render("tunas_queue.tv_page", {"branch": branch, "token": token})

    @http.route("/queue/tv/open", type="http", auth="user", csrf=False)
    def open_tv(self):
        branch = request.env["tq.branch"].search([
            ("active", "=", True), ("company_id", "=", request.env.user.company_id.id)], limit=1)
        if not branch:
            return request.redirect("/web#action=")
        return request.redirect(f"/queue/tv?token={branch.tv_token}")

    @http.route("/queue/tv/data", type="http", auth="public", csrf=False)
    def data(self, token=None, **kw):
        branch = self._branch(token)
        if not branch:
            return json_response({"ok": False, "error": "Token tidak valid."}, 403)
        Ticket = request.env["tq.ticket"].sudo()
        today = fields.Date.context_today(Ticket)
        base = [("branch_id", "=", branch.id), ("date", "=", today)]
        waiting = Ticket.search(base + [("state", "=", "waiting")],
                                order="ticket_type asc, checkin_time asc")
        booking = [t for t in waiting if t.ticket_type == "booking"]
        non_booking = [t for t in waiting if t.ticket_type != "booking"]
        current = Ticket.search(base + [("state", "in", ("called", "in_progress"))],
                                order="call_time desc", limit=1)
        announcements = request.env["tq.call_log"].sudo().search([
            ("ticket_id.branch_id", "=", branch.id),
            ("announced", "=", False),
        ], order="called_at asc, id asc", limit=10)
        now = fields.Datetime.now()

        def wait_min(t):
            return round((now - t.checkin_time).total_seconds() / 60.0, 1)

        payload = {
            "ok": True,
            "server_time": fields.Datetime.to_string(now),
            "branch": branch.name,
            "now_serving": None,
            "waiting": {
                "booking": [{"number": t.display_number, "plate": t.nopol,
                             "wait_min": wait_min(t)} for t in booking[:12]],
                "non_booking": [{"number": t.display_number, "plate": t.nopol,
                                 "wait_min": wait_min(t)} for t in non_booking[:12]],
            },
            "counts": {"booking": len(booking), "non_booking": len(non_booking)},
            "announcements": [{"id": c.id, "speech": c.speech,
                               "at": fmt_local(c.called_at, branch)} for c in announcements],
        }
        if current:
            payload["now_serving"] = {
                "number": current.display_number,
                "plate": current.nopol,
                "counter": current.counter_id.name if current.counter_id else "",
                "advisor": current.advisor_id.name if current.advisor_id else "",
                "called_at": fmt_local(current.call_time, branch),
                "speech": current._speech_text() if current.counter_id else "",
            }
        return json_response(payload)

    @http.route("/queue/tv/ack", type="http", auth="public", csrf=False, methods=["POST"])
    def ack(self, token=None, **kw):
        branch = self._branch(token)
        if not branch:
            return json_response({"ok": False}, 403)
        body = parse_body()
        ids = body.get("ids") or []
        if ids:
            logs = request.env["tq.call_log"].sudo().browse([int(i) for i in ids])
            logs.write({"announced": True, "announced_at": fields.Datetime.now()})
        return json_response({"ok": True})
