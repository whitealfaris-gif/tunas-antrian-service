#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Server tiruan IDMS untuk uji integrasi mode live.

Menyediakan endpoint sesuai kontrak Bab 8 blueprint:
  GET  /idms/api/v1/reservations?plate=&date=
  GET  /idms/api/v1/vehicles/{nopol}/last-work-order
  POST /idms/api/v1/work-orders
  POST /idms/api/v1/service-queue
  PATCH /idms/api/v1/service-queue/{id}

Kontrol gangguan lewat /__control:
  POST /__control {"mode":"normal"|"down"|"slow"|"error500","down_for_seconds":N}
"""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

STATE = {
    "mode": "normal",          # normal | down | slow | error500
    "down_until": 0.0,
    "requests": [],            # log semua permintaan masuk
}

RESERVATIONS = {
    "B 1234 XYZ": {
        "reservation_no": "RSV-LIVE-0781",
        "scheduled_arrival": "2026-12-10T10:30:00+07:00",
        "customer": {"name": "Budi Santoso", "type": "RETAIL", "phone": "0812-3456-7890"},
        "vehicle": {"brand": "Isuzu", "model": "Panther", "year": 2022,
                    "vin": "MHCNCR55SKJ012345", "plate_number": "B 1234 XYZ"},
        "service_type": "PERIODIC",
    },
    "B 5566 ABD": {
        "reservation_no": "RSV-LIVE-0790",
        "scheduled_arrival": "2026-12-10T11:00:00+07:00",
        "customer": {"name": "Ahmad Fauzi", "type": "FLEET", "phone": "0813-1111-2222"},
        "vehicle": {"brand": "Isuzu", "model": "Traga", "year": 2023,
                    "vin": "MHTRAGA2023FLEET1", "plate_number": "B 5566 ABD"},
        "service_type": "FLEET_MAINTENANCE",
    },
}
WORK_ORDERS = {
    "B 1234 XYZ": {"pkb_date": "2026-11-12", "brand": "Isuzu", "model": "Panther",
                   "year": 2022, "vin": "MHCNCR55SKJ012345", "plate_number": "B 1234 XYZ",
                   "customer": {"name": "Budi Santoso", "type": "RETAIL", "phone": "0812-3456-7890"}},
    "B 8891 KAA": {"pkb_date": "2026-11-12", "brand": "Isuzu", "model": "Panther",
                   "year": 2021, "vin": "MHCNCR55SKJ998877", "plate_number": "B 8891 KAA",
                   "customer": {"name": "Siti Aminah", "type": "RETAIL", "phone": "0813-2211-0099"}},
}
COUNTER = {"wo": 1000, "queue": 5000}
AUTH_TOKEN = "test-token-123"


def log(msg):
    print(msg, flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        return

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _gate(self):
        """Kembalikan (bool_blokir, alasan)."""
        mode = STATE["mode"]
        if mode == "down" and time.time() < STATE["down_until"]:
            return True, "down"
        if mode == "error500":
            return True, "error500"
        if mode == "slow":
            time.sleep(float(STATE.get("slow_seconds", 8)))
        return False, mode

    def _auth_ok(self):
        auth = self.headers.get("Authorization", "")
        return auth == f"Bearer {AUTH_TOKEN}"

    def _record(self, method, path):
        STATE["requests"].append({"method": method, "path": path, "t": time.time()})

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        self._record("GET", path)

        if path == "/__control":
            return self._json(200, {"mode": STATE["mode"], "requests": len(STATE["requests"])})

        blocked, why = self._gate()
        if blocked:
            if why == "error500":
                return self._json(500, {"error": {"code": "INTERNAL", "message": "simulated"}})
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"simulated downtime")
            return

        if path == "/idms/api/v1/reservations":
            if not self._auth_ok():
                return self._json(401, {"error": {"code": "UNAUTHORIZED"}})
            plate = (qs.get("plate") or [""])[0]
            res = RESERVATIONS.get(plate)
            data = [res] if res else []
            return self._json(200, {"found": bool(res), "data": data})

        if path.startswith("/idms/api/v1/vehicles/") and path.endswith("/last-work-order"):
            if not self._auth_ok():
                return self._json(401, {"error": {"code": "UNAUTHORIZED"}})
            nopol = path[len("/idms/api/v1/vehicles/"):-len("/last-work-order")]
            import urllib.parse
            nopol = urllib.parse.unquote(nopol)
            wo = WORK_ORDERS.get(nopol)
            if not wo:
                return self._json(404, {"error": {"code": "NOT_FOUND"}})
            return self._json(200, {"data": wo})

        return self._json(404, {"error": {"code": "NOT_FOUND", "path": path}})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        self._record("POST", path)

        if path == "/__control":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            STATE["mode"] = body.get("mode", "normal")
            secs = float(body.get("down_for_seconds", 0))
            STATE["down_until"] = time.time() + secs
            STATE["slow_seconds"] = float(body.get("slow_seconds", 8))
            log(f"[control] mode={STATE['mode']}")
            return self._json(200, {"ok": True, "mode": STATE["mode"]})

        blocked, why = self._gate()
        if blocked:
            if why == "error500":
                return self._json(500, {"error": {"code": "INTERNAL", "message": "simulated"}})
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"simulated downtime")
            return

        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            payload = {}

        if path == "/idms/api/v1/work-orders":
            if not self._auth_ok():
                return self._json(401, {"error": {"code": "UNAUTHORIZED"}})
            COUNTER["wo"] += 1
            return self._json(201, {"work_order_no": f"WO-LIVE-{COUNTER['wo']:04d}",
                                    "status": "CREATED"})

        if path == "/idms/api/v1/service-queue":
            if not self._auth_ok():
                return self._json(401, {"error": {"code": "UNAUTHORIZED"}})
            COUNTER["queue"] += 1
            return self._json(201, {"queue_id": f"SQ-LIVE-{COUNTER['queue']:04d}",
                                    "status": "RECEIVED"})

        return self._json(404, {"error": {"code": "NOT_FOUND", "path": path}})

    def do_PATCH(self):
        parsed = urlparse(self.path)
        path = parsed.path
        self._record("PATCH", path)

        blocked, why = self._gate()
        if blocked:
            if why == "error500":
                return self._json(500, {"error": {"code": "INTERNAL", "message": "simulated"}})
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"simulated downtime")
            return

        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            payload = {}

        if path.startswith("/idms/api/v1/service-queue/"):
            if not self._auth_ok():
                return self._json(401, {"error": {"code": "UNAUTHORIZED"}})
            qid = path.rsplit("/", 1)[-1]
            return self._json(200, {"queue_id": qid, "status": payload.get("status", "UPDATED")})

        return self._json(404, {"error": {"code": "NOT_FOUND", "path": path}})


def serve(port=8899):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    log(f"IDMS tiruan berjalan di 127.0.0.1:{port}")
    srv.serve_forever()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8899
    serve(port)


if __name__ == "__main__":
    main()
