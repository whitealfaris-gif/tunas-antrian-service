from odoo import fields, http
from odoo.exceptions import AccessError
from odoo.http import request

from .main import (current_branch, fail, json_response, parse_body, ticket_dict,
                   user_is_queue_admin)


class TqSecurityController(http.Controller):

    def _guard(self):
        user = request.env.user
        if not (user.has_group("tunas_queue.group_queue_security") or user_is_queue_admin(user)):
            raise AccessError("Halaman ini hanya untuk Security atau Admin.")

    def _branch(self):
        user = request.env.user
        advisor = request.env["tq.advisor"].search([("user_id", "=", user.id)], limit=1)
        return advisor.branch_id or current_branch(user)

    @http.route("/queue/security", type="http", auth="user", csrf=False)
    def page(self, **kw):
        self._guard()
        branch = self._branch()
        return request.render("tunas_queue.security_page", {
            "branch": branch,
            "user_name": request.env.user.name,
        })

    @http.route("/queue/security/list", type="http", auth="user", csrf=False)
    def list_today(self, **kw):
        self._guard()
        branch = self._branch()
        today = fields.Date.context_today(request.env["tq.ticket"])
        tickets = request.env["tq.ticket"].search([
            ("branch_id", "=", branch.id), ("date", "=", today),
        ], order="checkin_time desc", limit=50)
        return json_response({"ok": True, "tickets": [ticket_dict(t) for t in tickets]})

    @http.route("/queue/security/checkin", type="http", auth="user", csrf=False, methods=["POST"])
    def checkin(self, **kw):
        self._guard()
        body = parse_body()
        nopol = body.get("nopol") or ""
        branch = self._branch()
        try:
            ticket, created = request.env["tq.ticket"].create_from_checkin(nopol, branch)
        except Exception as exc:  # noqa: BLE001
            return fail(exc)
        data = ticket_dict(ticket)
        if not created:
            return json_response({
                "ok": True, "duplicate": True, "ticket": data,
                "message": f"Nomor polisi sudah check-in: {ticket.display_number}.",
            })
        return json_response({"ok": True, "duplicate": False, "ticket": data})

    @http.route("/queue/security/edit", type="http", auth="user", csrf=False, methods=["POST"])
    def edit_nopol(self, **kw):
        self._guard()
        body = parse_body()
        try:
            ticket = request.env["tq.ticket"].browse(int(body.get("ticket_id") or 0)).exists()
            if not ticket:
                raise AccessError("Tiket tidak ditemukan.")
            ticket.action_edit_nopol(body.get("nopol") or "", body.get("reason") or "")
        except Exception as exc:  # noqa: BLE001
            return fail(exc)
        return json_response({"ok": True, "ticket": ticket_dict(ticket)})


    @http.route("/queue/security/gate-pass", type="http", auth="user", csrf=False)
    def gate_pass(self, token=None, **kw):
        """Halaman gate pass Retail berisi QR yang dapat dicetak/ditampilkan."""
        self._guard()
        ticket = request.env["tq.ticket"].search([
            ("gate_pass_token", "=", token or ""), ("state", "=", "finished"),
        ], limit=1) if token else request.env["tq.ticket"]
        if not ticket:
            return request.render("tunas_queue.gate_pass_invalid", {})
        if ticket.customer_type != "retail":
            return request.render("tunas_queue.gate_pass_invalid", {})
        return request.render("tunas_queue.gate_pass_page", {
            "ticket": ticket,
            "gate_url": f"/queue/gate/{ticket.gate_pass_token}",
        })

    @http.route("/queue/gate/<string:token>", type="http", auth="user", csrf=False)
    def gate_verify(self, token=None, **kw):
        """Verifikasi QR gate pass: hanya memindai, tidak mengubah status."""
        ticket = request.env["tq.ticket"].search([
            ("gate_pass_token", "=", token or ""), ("state", "=", "finished"),
        ], limit=1) if token else request.env["tq.ticket"]
        if not ticket:
            return request.render("tunas_queue.gate_pass_invalid", {})
        if ticket.customer_type != "retail":
            return request.render("tunas_queue.gate_pass_invalid", {})
        return request.render("tunas_queue.gate_pass_verify", {"ticket": ticket})

    @http.route("/queue/security/gate-pass-data/<int:ticket_id>", type="http", auth="user", csrf=False)
    def gate_pass_data(self, ticket_id, **kw):
        """Data untuk gerbang cetak QR di halaman Security."""
        self._guard()
        ticket = request.env["tq.ticket"].browse(ticket_id).exists()
        if not ticket or not ticket.gate_pass_token:
            return json_response({"ok": False, "error": "Gate pass belum tersedia."}, 404)
        return json_response({
            "ok": True,
            "token": ticket.gate_pass_token,
            "number": ticket.display_number,
            "nopol": ticket.nopol,
            "gate_url": f"/queue/gate/{ticket.gate_pass_token}",
            "gate_pass_url": f"/queue/security/gate-pass?token={ticket.gate_pass_token}",
        })


    @http.route("/queue/security/gate-pass-qr/<string:token>", type="http", auth="user", csrf=False)
    def gate_pass_qr(self, token=None, **kw):
        """PNG QR gate pass untuk customer Retail yang sudah lunas."""
        import io
        import qrcode
        ticket = request.env["tq.ticket"].search([
            ("gate_pass_token", "=", token or ""), ("state", "=", "finished"),
        ], limit=1) if token else request.env["tq.ticket"]
        if not ticket or ticket.customer_type != "retail":
            return request.make_response(
                "Gate pass tidak ditemukan", status=404,
                headers=[("Content-Type", "text/plain")])
        data = request.httprequest.host_url.rstrip("/") + f"/queue/gate/{ticket.gate_pass_token}"
        img = qrcode.make(data)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return request.make_response(
            buf.getvalue(),
            headers=[("Content-Type", "image/png"),
                     ("Content-Disposition", f'inline; filename="gatepass-{ticket.display_number}.png"')])

    @http.route("/queue/security/checkout", type="http", auth="user", csrf=False, methods=["POST"])
    def checkout(self, **kw):
        self._guard()
        body = parse_body()
        branch = self._branch()
        today = fields.Date.context_today(request.env["tq.ticket"])
        nopol = request.env["tq.ticket"]._normalize_nopol(body.get("nopol") or "")
        ticket = request.env["tq.ticket"].search([
            ("branch_id", "=", branch.id), ("date", "=", today),
            ("nopol", "=", nopol), ("state", "=", "finished"),
        ], limit=1)
        if not ticket:
            return json_response({
                "ok": False,
                "error": "Tiket selesai tidak ditemukan. Pastikan layanan sudah diselesaikan SA."}, 404)
        try:
            ticket.action_gate_out(paid=bool(body.get("paid")))
        except Exception as exc:  # noqa: BLE001
            return fail(exc)
        return json_response({"ok": True, "ticket": ticket_dict(ticket)})
