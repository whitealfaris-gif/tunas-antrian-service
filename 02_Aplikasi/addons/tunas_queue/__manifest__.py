{
    "name": "Tunas Queue — Sistem Antrian Service Bengkel",
    "version": "18.0.1.0.0",
    "summary": "Antrian Booking/Non-Booking, dashboard TV, pemanggilan SA, integrasi IDMS",
    "description": """
Sistem antrian service bengkel untuk Tunas.
- Check-in Security (web responsif) dengan nomor Booking B-001 / Non-Booking N-001
- Dashboard Service Advisor dan monitor TV dengan suara Bahasa Indonesia
- Integrasi IDMS: Reservation, Vehicle/Work Order, Service Queue (mode mock/live)
- Laporan waktu tunggu dan waktu layanan per Service Advisor
""",
    "author": "Lioni",
    "website": "https://example.com",
    "category": "Services/Field Service",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "security/rules.xml",
        "data/queue_data.xml",
        "data/ir_cron.xml",
        "views/branch_views.xml",
        "views/counter_views.xml",
        "views/advisor_views.xml",
        "views/ticket_views.xml",
        "views/idms_log_views.xml",
        "views/menu.xml",
        "templates/tv.xml",
        "templates/gate_pass.xml",
        "templates/security.xml",
        "templates/sa.xml",
    ],
    "installable": True,
    "application": True,
}
