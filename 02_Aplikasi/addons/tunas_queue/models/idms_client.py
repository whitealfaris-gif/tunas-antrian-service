import hashlib
import json
import logging
import time
from datetime import timedelta

import requests

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class TqIdmsClient(models.AbstractModel):
    _name = "tq.idms.client"
    _description = "Adapter Integrasi IDMS"

    # ------------------------------------------------------------------ config
    @api.model
    def _param(self, key, default=None):
        return self.env["ir.config_parameter"].sudo().get_param(key, default)

    @api.model
    def _mode(self):
        return (self._param("tq.idms.mode", "mock") or "mock").lower()

    @api.model
    def _timeout(self):
        try:
            return float(self._param("tq.idms.timeout", "5") or 5)
        except ValueError:
            return 5.0

    # ------------------------------------------------------------------ inquiry
    @api.model
    def inquiry(self, nopol, branch):
        """Kembalikan reservasi + data kendaraan untuk satu nopol."""
        if self._mode() == "mock":
            return self._mock_inquiry(nopol)
        result = {"reservations": [], "vehicle": None, "customer": None,
                  "work_order": None, "error": None}
        try:
            base = (self._param("tq.idms.base_url", "") or "").rstrip("/")
            token = self._param("tq.idms.token", "")
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            today = fields.Date.context_today(self)
            r = requests.get(
                f"{base}/idms/api/v1/reservations",
                params={"plate": nopol, "date": today.isoformat()},
                headers=headers, timeout=self._timeout())
            if r.status_code == 200:
                payload = r.json() or {}
                for item in payload.get("data") or []:
                    result["reservations"].append(self._normalize_reservation(item))
            elif r.status_code != 404:
                result["error"] = f"Reservation HTTP {r.status_code}"
            v = requests.get(
                f"{base}/idms/api/v1/vehicles/{requests.utils.quote(nopol)}/last-work-order",
                headers=headers, timeout=self._timeout())
            if v.status_code == 200:
                data = (v.json() or {}).get("data") or {}
                result["vehicle"] = self._normalize_vehicle(data.get("vehicle") or data)
                result["customer"] = self._normalize_customer(data.get("customer") or {})
                result["work_order"] = {"pkb_date": data.get("pkb_date")}
            elif v.status_code != 404:
                result["error"] = result["error"] or f"Vehicle HTTP {v.status_code}"
        except Exception as exc:  # noqa: BLE001 - integrasi eksternal
            _logger.warning("IDMS inquiry gagal: %s", exc)
            result["error"] = str(exc)
        return result

    @api.model
    def _normalize_reservation(self, item):
        return {
            "reservation_no": item.get("reservation_no"),
            "scheduled_arrival": item.get("scheduled_arrival"),
            "customer": self._normalize_customer(item.get("customer") or {}),
            "vehicle": self._normalize_vehicle(item.get("vehicle") or {}),
            "service_type": item.get("service_type"),
        }

    @api.model
    def _normalize_customer(self, customer):
        return {
            "name": customer.get("name"),
            "type": (customer.get("type") or "NEW").upper(),
            "phone": customer.get("phone"),
        }

    @api.model
    def _normalize_vehicle(self, vehicle):
        return {
            "brand": vehicle.get("brand"),
            "model": vehicle.get("model"),
            "year": vehicle.get("year"),
            "vin": vehicle.get("vin"),
            "plate": vehicle.get("plate_number"),
        }

    # ------------------------------------------------------------------ mock
    @api.model
    def _mock_inquiry(self, nopol):
        today = fields.Date.context_today(self)
        fixtures = {
            "B 1234 XYZ": {
                "reservation": {
                    "reservation_no": "RSV-2026-0781",
                    "scheduled_arrival": f"{today} 10:30:00",
                    "customer": {"name": "Budi Santoso", "type": "RETAIL", "phone": "0812-3456-7890"},
                    "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2022,
                                "vin": "MHCNCR55SKJ012345", "plate_number": nopol},
                    "service_type": "PERIODIC",
                },
                "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2022,
                            "vin": "MHCNCR55SKJ012345", "plate_number": nopol},
                "customer": {"name": "Budi Santoso", "type": "RETAIL", "phone": "0812-3456-7890"},
                "pkb_date": f"{today}",
            },
            "B 5566 ABD": {
                "reservation": {
                    "reservation_no": "RSV-2026-0790",
                    "scheduled_arrival": f"{today} 11:00:00",
                    "customer": {"name": "Ahmad Fauzi", "type": "FLEET", "phone": "0813-1111-2222"},
                    "vehicle": {"brand": "Isuzu", "model": "Traga", "year": 2023,
                                "vin": "MHTRAGA2023FLEET1", "plate_number": nopol},
                    "service_type": "FLEET_MAINTENANCE",
                },
                "vehicle": {"brand": "Isuzu", "model": "Traga", "year": 2023,
                            "vin": "MHTRAGA2023FLEET1", "plate_number": nopol},
                "customer": {"name": "Ahmad Fauzi", "type": "FLEET", "phone": "0813-1111-2222"},
                "pkb_date": f"{today}",
            },
            "B 8891 KAA": {
                "reservation": None,
                "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2021,
                            "vin": "MHCNCR55SKJ998877", "plate_number": nopol},
                "customer": {"name": "Siti Aminah", "type": "RETAIL", "phone": "0813-2211-0099"},
                "pkb_date": "2026-11-12",
            },
            "B 7777 NEW": {
                "reservation": None, "vehicle": None, "customer": None, "pkb_date": None,
            },
        }
        fixture = fixtures.get(nopol)
        if fixture is None:
            digest = int(hashlib.sha1(nopol.encode()).hexdigest(), 16)
            has_booking = digest % 3 != 0
            hour = 9 + digest % 8
            fixture = {
                "reservation": {
                    "reservation_no": f"RSV-MOCK-{digest % 10000:04d}",
                    "scheduled_arrival": f"{today} {hour:02d}:30:00",
                    "customer": {"name": f"Customer {nopol}", "type": "RETAIL", "phone": ""},
                    "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2020,
                                "vin": f"MOCK{digest % 1000000:06d}", "plate_number": nopol},
                    "service_type": "PERIODIC",
                } if has_booking else None,
                "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2020,
                            "vin": f"MOCK{digest % 1000000:06d}", "plate_number": nopol},
                "customer": {"name": f"Customer {nopol}", "type": "RETAIL", "phone": ""},
                "pkb_date": f"{today}",
            }
        reservations = [fixture["reservation"]] if fixture.get("reservation") else []
        return {
            "reservations": reservations,
            "vehicle": fixture.get("vehicle"),
            "customer": fixture.get("customer"),
            "work_order": {"pkb_date": fixture.get("pkb_date")},
            "error": None,
        }

    # ------------------------------------------------------------------ outbox
    @api.model
    def _payload(self, ticket, status):
        return {
            "branch_code": ticket.branch_id.code,
            "queue_number": ticket.display_number,
            "queue_type": "BOOKING" if ticket.ticket_type == "booking" else "NON_BOOKING",
            "plate_number": ticket.nopol,
            "checkin_time": fields.Datetime.to_string(ticket.checkin_time),
            "customer_type": (ticket.customer_type or "new").upper(),
            "status": status,
            "advisor_code": ticket.advisor_id.id if ticket.advisor_id else None,
            "counter_code": ticket.counter_id.code if ticket.counter_id else None,
            "source": "QUEUE_APP",
        }

    @api.model
    def enqueue_service_queue(self, ticket):
        log = self.env["tq.idms_log"].create({
            "ticket_id": ticket.id,
            "endpoint": "/idms/api/v1/service-queue",
            "method": "POST",
            "request": json.dumps(self._payload(ticket, "WAITING"), ensure_ascii=False, indent=1),
            "sync_state": "pending",
        })
        if self._mode() == "mock":
            self.process_log(log)
        return log

    @api.model
    def create_work_order(self, ticket):
        """Soal langkah 10: Mulai Layani → buat PKB/WO di IDMS.
        Mode mock mengembalikan nomor WO tiruan; mode live memanggil API IDMS.
        Selalu mengembalikan dict {'work_order_no': ..., 'idms_state': ...}."""
        result = {"work_order_no": None, "idms_state": "synced"}
        if self._mode() == "mock":
            result["work_order_no"] = f"WO-MOCK-{ticket.id or 0:04d}"
            return result
        try:
            base = (self._param("tq.idms.base_url", "") or "").rstrip("/")
            token = self._param("tq.idms.token", "")
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            payload = {
                "plate": ticket.nopol,
                "customer_name": ticket.customer_name,
                "branch_code": ticket.branch_id.code,
                "advisor": ticket.advisor_id.name if ticket.advisor_id else None,
            }
            r = requests.post(
                f"{base}/idms/api/v1/work-orders",
                json=payload, headers=headers, timeout=self._timeout())
            if 200 <= r.status_code < 300:
                data = r.json() or {}
                result["work_order_no"] = data.get("work_order_no") or data.get("id")
            else:
                result["idms_state"] = "failed"
                _logger.warning("IDMS create_work_order gagal: HTTP %s", r.status_code)
        except Exception as e:
            result["idms_state"] = "failed"
            _logger.warning("IDMS create_work_order error: %s", e)
        return result

    def enqueue_status(self, ticket):
        log = self.env["tq.idms_log"].create({
            "ticket_id": ticket.id,
            "endpoint": f"/idms/api/v1/service-queue/{ticket.idms_queue_id or ''}".rstrip("/"),
            "method": "PATCH",
            "request": json.dumps(self._payload(ticket, ticket.state.upper()), ensure_ascii=False, indent=1),
            "sync_state": "pending",
        })
        if self._mode() == "mock":
            self.process_log(log)
        return log

    @api.model
    def process_log(self, log):
        if log.sync_state != "pending":
            return
        ticket = log.ticket_id
        if self._mode() == "mock":
            log.write({
                "sync_state": "sent",
                "http_status": 200,
                "response": json.dumps({
                    "queue_id": f"SQ-{ticket.id or 'NEW'}",
                    "status": "RECEIVED",
                    "mode": "mock",
                }, ensure_ascii=False),
                "attempts": log.attempts + 1,
            })
            if ticket:
                ticket.write({
                    "idms_state": "synced",
                    "idms_queue_id": f"SQ-{ticket.id}",
                })
            return

        started = time.time()
        base = (self._param("tq.idms.base_url", "") or "").rstrip("/")
        token = self._param("tq.idms.token", "")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            r = requests.request(
                log.method or "POST", f"{base}{log.endpoint}",
                data=log.request or "{}", headers=headers, timeout=self._timeout())
            duration = int((time.time() - started) * 1000)
            log.write({
                "http_status": r.status_code,
                "duration_ms": duration,
                "response": (r.text or "")[:4000],
            })
            if 200 <= r.status_code < 300:
                log.write({"sync_state": "sent", "attempts": log.attempts + 1})
                if ticket:
                    payload = {}
                    try:
                        payload = r.json() or {}
                    except ValueError:
                        pass
                    ticket.write({
                        "idms_state": "synced",
                        "idms_queue_id": payload.get("queue_id") or ticket.idms_queue_id,
                    })
            else:
                self._retry(log, f"HTTP {r.status_code}")
        except Exception as exc:  # noqa: BLE001
            log.write({"duration_ms": int((time.time() - started) * 1000)})
            self._retry(log, str(exc))

    @api.model
    def _retry(self, log, error):
        attempts = log.attempts + 1
        delay_min = min(2 ** attempts, 60)
        values = {
            "attempts": attempts,
            "error": error[:1000],
            "next_attempt": fields.Datetime.now() + timedelta(minutes=delay_min),
            "sync_state": "pending" if attempts < 5 else "failed",
        }
        log.write(values)
        if attempts >= 5 and log.ticket_id:
            log.ticket_id.write({"idms_state": "failed"})
