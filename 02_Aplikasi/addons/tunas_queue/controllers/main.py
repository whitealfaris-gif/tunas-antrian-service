import json
from datetime import datetime

import pytz
from werkzeug.wrappers import Response

from odoo import fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request


def json_response(data, status=200):
    return Response(json.dumps(data, ensure_ascii=False, default=str),
                    status=status, content_type="application/json; charset=utf-8")


def parse_body():
    raw = request.httprequest.data or b"{}"
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


def current_branch(user=None):
    user = user or request.env.user
    branch = request.env["tq.branch"].search([
        ("active", "=", True), ("company_id", "=", user.company_id.id)], limit=1)
    return branch


def user_is_queue_admin(user=None):
    user = user or request.env.user
    return user.has_group("tunas_queue.group_queue_admin")


def fmt_local(dt, branch, pattern="%H:%M"):
    if not dt:
        return ""
    tz = pytz.timezone(branch.timezone or "Asia/Jakarta")
    return pytz.utc.localize(dt).astimezone(tz).strftime(pattern)


def ticket_dict(ticket):
    branch = ticket.branch_id
    return {
        "id": ticket.id,
        "number": ticket.display_number,
        "nopol": ticket.nopol,
        "type": ticket.ticket_type,
        "state": ticket.state,
        "customer": ticket.customer_name or "",
        "customer_type": ticket.customer_type,
        "vehicle": ticket.vehicle_model or "",
        "phone": ticket.phone or "",
        "counter": ticket.counter_id.name if ticket.counter_id else "",
        "advisor": ticket.advisor_id.name if ticket.advisor_id else "",
        "checkin": fmt_local(ticket.checkin_time, branch),
        "called_at": fmt_local(ticket.call_time, branch),
        "wait_min": round(ticket.wait_minutes or 0, 1),
        "service_min": round(ticket.service_minutes or 0, 1),
        "speech": ticket._speech_text() if ticket.counter_id else "",
        "idms_state": ticket.idms_state,
        "idms_work_order_no": ticket.idms_work_order_no or "",
        "gate_pass_token": ticket.gate_pass_token or "",
        "is_paid": ticket.is_paid,
    }


def fail(exc, status=400):
    return json_response({"ok": False, "error": str(exc)}, status=status)
