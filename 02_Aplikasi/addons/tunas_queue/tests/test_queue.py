from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestQueue(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.branch = cls.env["tq.branch"].create({
            "name": "Test", "code": "TST", "closing_hour": 17.0,
            "tolerance_days": 2, "max_call": 3, "timezone": "Asia/Jakarta",
        })
        cls.counter = cls.env["tq.counter"].create({
            "name": "Meja 9", "code": "M09", "branch_id": cls.branch.id,
        })
        cls.advisor = cls.env["tq.advisor"].create({
            "user_id": cls.env.user.id, "branch_id": cls.branch.id,
            "counter_id": cls.counter.id,
        })
        cls.env["ir.config_parameter"].sudo().set_param("tq.idms.mode", "mock")

    def test_normalize_and_validate(self):
        Ticket = self.env["tq.ticket"]
        self.assertEqual(Ticket._normalize_nopol(" b  1234 xyz "), "B 1234 XYZ")
        with self.assertRaises(ValidationError):
            Ticket._validate_nopol("XX")

    def test_booking_and_duplicate(self):
        Ticket = self.env["tq.ticket"]
        ticket, created = Ticket.create_from_checkin("B 1234 XYZ", self.branch)
        self.assertTrue(created)
        self.assertEqual(ticket.ticket_type, "booking")
        self.assertTrue(ticket.display_number.startswith("B-"))
        again, created2 = Ticket.create_from_checkin("B 1234 XYZ", self.branch)
        self.assertFalse(created2)
        self.assertEqual(ticket, again)

    def test_non_booking_new_customer(self):
        ticket, created = self.env["tq.ticket"].create_from_checkin("B 7777 NEW", self.branch)
        self.assertTrue(created)
        self.assertEqual(ticket.ticket_type, "non_booking")
        self.assertTrue(ticket.is_new_customer)
        self.assertEqual(ticket.idms_state, "synced")

    def test_numbering(self):
        Ticket = self.env["tq.ticket"]
        t1, _ = Ticket.create_from_checkin("B 8891 KAA", self.branch)
        t2, _ = Ticket.create_from_checkin("B 7777 NEW", self.branch)
        self.assertEqual(t1.number + 1, t2.number)

    def test_call_locking(self):
        ticket, _ = self.env["tq.ticket"].create_from_checkin("B 1234 XYZ", self.branch)
        ticket.action_call(advisor=self.advisor, counter=self.counter)
        self.assertEqual(ticket.state, "called")
        self.assertEqual(ticket.call_count, 1)
        with self.assertRaises(UserError):
            ticket.action_call(advisor=self.advisor, counter=self.counter)

    def test_speech(self):
        ticket, _ = self.env["tq.ticket"].create_from_checkin("B 1234 XYZ", self.branch)
        ticket.action_call(advisor=self.advisor, counter=self.counter)
        speech = ticket._speech_text()
        self.assertIn("B satu", speech)  # sesuai contoh soal "B 1", tanpa leading zero
        self.assertIn("satu dua tiga empat", speech)

    def test_tolerance(self):
        Ticket = self.env["tq.ticket"]
        today = fields.Date.today()
        res = [{"scheduled_arrival": f"{today} 10:30:00"}]
        self.assertIsNotNone(Ticket._pick_reservation(res, self.branch, today))
        old = [{"scheduled_arrival": f"{today - __import__('datetime').timedelta(days=5)} 10:30:00"}]
        self.assertIsNone(Ticket._pick_reservation(old, self.branch, today))


    def test_gate_pass_token_retail(self):
        """Retail selesai → gate_pass_token terisi; Fleet tidak."""
        Ticket = self.env["tq.ticket"]
        t, _ = Ticket.create_from_checkin("B 1234 XYZ", self.branch)
        self.assertEqual(t.customer_type, "retail")
        t.action_call(advisor=self.advisor, counter=self.counter)
        t.action_start()
        t.action_finish()
        self.assertTrue(t.gate_pass_token, "Retail harus punya token gate pass")

    def test_gate_pass_fleet_has_no_token(self):
        Ticket = self.env["tq.ticket"]
        t, _ = Ticket.create_from_checkin("B 5566 ABD", self.branch)
        self.assertEqual(t.customer_type, "fleet")
        t.action_call(advisor=self.advisor, counter=self.counter)
        t.action_start()
        t.action_finish()
        self.assertFalse(t.gate_pass_token, "Fleet tidak memakai QR gate pass")

    def test_work_order_created_on_start(self):
        """Soal langkah 10: Mulai Layani → PKB di IDMS (mode mock)."""
        Ticket = self.env["tq.ticket"]
        t, _ = Ticket.create_from_checkin("B 1234 XYZ", self.branch)
        self.assertFalse(t.idms_work_order_no)
        t.action_call(advisor=self.advisor, counter=self.counter)
        t.action_start()
        self.assertTrue(t.idms_work_order_no, "PKB IDMS harus terisi setelah Mulai Layani")
        self.assertIn("WO-MOCK", t.idms_work_order_no)

    def test_parse_scheduled_iso_offset(self):
        """IDMS dapat mengirim ISO 8601 dengan offset zona (+07:00).
        fields.Datetime.to_datetime tidak menerimanya; _parse_scheduled harus aman."""
        Ticket = self.env["tq.ticket"]
        cases = [
            ("2026-12-10T10:30:00+07:00", (2026, 12, 10, 10, 30)),
            ("2026-12-10T10:30:00Z", (2026, 12, 10, 10, 30)),
            ("2026-12-10 10:30:00", (2026, 12, 10, 10, 30)),
            ("2026-12-10", (2026, 12, 10, 0, 0)),
        ]
        for raw, want in cases:
            dt = Ticket._parse_scheduled(raw)
            self.assertIsNotNone(dt, "gagal parse %s" % raw)
            got = (dt.year, dt.month, dt.day, dt.hour, dt.minute)
            self.assertEqual(got, want, "%s -> %s" % (raw, got))
        self.assertIsNone(Ticket._parse_scheduled(None))
        self.assertIsNone(Ticket._parse_scheduled(""))
