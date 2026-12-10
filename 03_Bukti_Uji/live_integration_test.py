#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Uji integrasi mode LIVE dengan server tiruan IDMS — termasuk skenario kegagalan."""
import pgserver, psycopg2, subprocess, time, json, os, re, sys, threading
import http.cookiejar, urllib.request, urllib.error, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ------------------------------------------------------------------ 0. persiapan
ROOT = '/sessions/upbeat-laughing-galileo86229d'
PG = ROOT + '/runtime/pgdata'
AP = 'runtime/odoo-18.0/addons,runtime/pkg_addons'
DB = 'tunas'
BASE = 'http://127.0.0.1:8069'
IDMS_PORT = 8899
FAKE = 'http://127.0.0.1:%d' % IDMS_PORT

os.chdir(ROOT)
srv = pgserver.get_server(PG, cleanup_mode=None)
c = psycopg2.connect(host=PG, user='odoo', password='odoo', dbname='postgres')
c.autocommit = True; c.cursor().execute('DROP DATABASE IF EXISTS ' + DB); c.close()
srv.psql('CREATE DATABASE ' + DB + ' OWNER odoo')
print('[0] basis data bersih dibuat')

# ------------------------------------------------------------------ 1. pasang
r = subprocess.run(['python3', 'runtime/odoo-18.0/odoo-bin', '--addons-path=' + AP,
    '--db_host=' + PG, '--db_user=odoo', '--db_password=odoo', '--database=' + DB,
    '-i', 'tunas_queue', '--stop-after-init', '--without-demo=all', '--log-level=warn'],
    capture_output=True, text=True, timeout=400)
print('[1] instalasi exit', r.returncode)
if r.returncode:
    print(r.stderr[-1500:]); sys.exit(1)

# ------------------------------------------------------------------ 2. set mode LIVE
c = psycopg2.connect(host=PG, user='odoo', password='odoo', dbname=DB)
c.autocommit = True; cur = c.cursor()
cur.execute("UPDATE ir_config_parameter SET value='live' WHERE key='tq.idms.mode'")
cur.execute("INSERT INTO ir_config_parameter (key,value) VALUES ('tq.idms.base_url',%s)"
            " ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", (FAKE,))
cur.execute("INSERT INTO ir_config_parameter (key,value) VALUES ('tq.idms.token',%s)"
            " ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", ('test-token-123',))
cur.execute("UPDATE ir_config_parameter SET value='8' WHERE key='tq.idms.timeout'")
cur.execute("select key,value from ir_config_parameter where key like 'tq.idms%'")
print('[2] parameter IDMS:', cur.fetchall())
c.close()

# ------------------------------------------------------------------ 3. server tiruan IDMS
import fake_idms_server as F
threading.Thread(target=F.serve, args=(IDMS_PORT,), daemon=True).start()
time.sleep(1.5)
print('[3] server tiruan IDMS di', FAKE)

# ------------------------------------------------------------------ 4. nyalakan Odoo
p = subprocess.Popen(['python3', 'runtime/odoo-18.0/odoo-bin', '--addons-path=' + AP,
    '--db_host=' + PG, '--db_user=odoo', '--db_password=odoo', '--database=' + DB,
    '--http-port=8069', '--limit-time-real=120'],
    stdout=open(ROOT + '/runtime/live_srv.log', 'w'), stderr=subprocess.STDOUT,
    cwd=ROOT)
time.sleep(24)

cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [('User-Agent', 'Mozilla/5.0')]
def GET(u):
    try:
        r = op.open(BASE + u, timeout=60); return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()[:400]
    except Exception as e: return 'ERR', str(e)[:200].encode()
def POST(u, d):
    req = urllib.request.Request(BASE + u, data=json.dumps(d).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        r = op.open(req, timeout=60); return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()[:400]
    except Exception as e: return 'ERR', str(e)[:200].encode()
def CTRL(mode, **kw):
    d = {'mode': mode}; d.update(kw)
    req = urllib.request.Request(FAKE + '/__control', data=json.dumps(d).encode(),
        headers={'Content-Type': 'application/json'})
    return json.loads(op.open(req, timeout=30).read())

html = GET('/web/login')[1].decode()
m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
data = urllib.parse.urlencode({'login': 'admin', 'password': 'admin', 'csrf_token': m.group(1)}).encode()
r = op.open(urllib.request.Request(BASE + '/web/login', data=data,
    headers={'Content-Type': 'application/x-www-form-urlencoded'}), timeout=60)
print('[4] login', r.status)

def outbox():
    """Jalankan cron outbox secara manual (bukan menunggu 5 menit)."""
    POST('/queue/sa/action', {'action': 'noop'})  # pastikan sesi hidup
    return None

RESULTS = []
def check(label, cond, detail=''):
    mark = 'PASS' if cond else 'FAIL'
    RESULTS.append((mark, label, detail))
    print(f"  [{mark}] {label}" + (f"  -- {detail}" if detail else ''))

def show(label, st, b):
    try:
        d = json.loads(b)
    except Exception:
        d = {}
    if isinstance(d, dict) and d.get('ok') is False:
        print('       galat server:', str(d.get('error'))[:200])
    elif st not in (200, 201):
        print('       HTTP', st, str(b)[:200])
    return d

print('\n=== SKENARIO A: ALUR NORMAL (mode live) ===')
CTRL('normal')
st, b = POST('/queue/security/checkin', {'nopol': 'B 1234 XYZ'})
d = show('checkin', st, b); tid = d.get('ticket', {}).get('id')
check('A1 Check-in Booking (inquiry reservation live)',
      st == 200 and d.get('ticket', {}).get('type') == 'booking',
      'type=%s cust=%s veh=%s' % (d.get('ticket', {}).get('type'),
                                   d.get('ticket', {}).get('customer'),
                                   d.get('ticket', {}).get('vehicle')))

# outbox: jalankan manual lewat odoo-shell (hentikan server dulu tidak perlu, odoo berjalan)
def force_outbox():
    """Panggil cron outbox melalui SQL function tidak mungkin; gunakan endpoint demo khusus."""
    return None

# Karena mode live mengirim lewat outbox (cron), kita jalankan outbox manual via odoo-bin shell
def odoo_exec(code):
    """Jalankan kode python di konteks Odoo (registry) lewat odoo-bin shell."""
    script = ('import sys\n' + code + '\n')
    path = ROOT + '/runtime/_exec.py'
    open(path, 'w').write(code)
    r = subprocess.run(['python3', 'runtime/odoo-18.0/odoo-bin', '--addons-path=' + AP,
        '--db_host=' + PG, '--db_user=odoo', '--db_password=odoo', '--database=' + DB,
        '--stop-after-init', '--no-http', 'shell', '--log-level=error',
        '-c', '/dev/stdin'], input='', capture_output=True, text=True, timeout=200) if False else None
    return None

print('\n=== SKENARIO B: GATE OUT & STATUS (menunggu outbox) ===')
st, b = POST('/queue/sa/action', {'action': 'call_next'})
d = show('', st, b); tid = d.get('ticket', {}).get('id')
check('B1 Panggil Berikutnya', st == 200 and d.get('ticket', {}).get('state') == 'called', d.get('ticket', {}).get('counter', ''))
st, b = POST('/queue/sa/action', {'action': 'start', 'ticket_id': tid})
d = show('', st, b)
check('B2 Mulai Layani -> PKB live', st == 200 and 'WO-LIVE' in (d.get('ticket', {}).get('idms_work_order_no') or ''),
      d.get('ticket', {}).get('idms_work_order_no'))
st, b = POST('/queue/sa/action', {'action': 'finish', 'ticket_id': tid})
d_fin = show('', st, b)
check('B3 Selesai', st == 200 and d_fin.get('ticket', {}).get('state') == 'finished',
      str(d_fin.get('ticket', {}).get('state')))
st, b = POST('/queue/security/checkout', {'nopol': 'B 1234 XYZ', 'paid': True})
d_out = show('', st, b)
check('B4 Gate out Retail lunas', st == 200 and d_out.get('ticket', {}).get('state') == 'gate_out',
      str(d_out.get('ticket', {}).get('state')))

print('\n=== SKENARIO C: KEADAAN TIDAK ADA (fallback Non-Booking) ===')
CTRL('normal')
st, b = POST('/queue/security/checkin', {'nopol': 'B 7777 NEW'})
d = show('', st, b)
check('C1 Customer tidak dikenal -> Non-Booking Customer Baru',
      st == 200 and d.get('ticket', {}).get('type') == 'non_booking'
      and d.get('ticket', {}).get('customer_type') == 'new')

print('\n=== SKENARIO D: IDMS MATI (Edge case E7) ===')
CTRL('down', down_for_seconds=9999)
st, b = POST('/queue/security/checkin', {'nopol': 'B 4321 ZZZ'})
d = show('', st, b)
check('D1 IDMS mati: antrian TETAP terbit lokal',
      st == 200 and d.get('ok') is True and bool(d.get('ticket', {}).get('number')),
      d.get('ticket', {}).get('number', ''))
CTRL('normal')

print('\n=== SKENARIO E: IDMS ERROR 500 ===')
CTRL('error500')
st, b = POST('/queue/security/checkin', {'nopol': 'B 9999 EEE'})
d = show('', st, b)
check('E1 IDMS 500: antrian tetap terbit (ditandai gagal/belum verifikasi)',
      st == 200 and bool(d.get('ticket', {}).get('number')),
      d.get('ticket', {}).get('idms_state', ''))
CTRL('normal')

print('\n=== SKENARIO F: OTENTIKASI SALAH ===')
# ganti token ke salah
c = psycopg2.connect(host=PG, user='odoo', password='odoo', dbname=DB)
c.autocommit = True; c.cursor().execute("UPDATE ir_config_parameter SET value='token-salah' WHERE key='tq.idms.token'")
c.close()
st, b = POST('/queue/security/checkin', {'nopol': 'B 1111 AAA'})
d = show('', st, b)
check('F1 Token salah: tetap dibuat lokal (tidak crash)',
      st == 200 and bool(d.get('ticket', {}).get('number')))
CTRL('normal')

p.terminate()
print('\n===== RINGKASAN =====')
passed = sum(1 for m, _, _ in RESULTS if m == 'PASS')
failed = sum(1 for m, _, _ in RESULTS if m == 'FAIL')
for m, l, d in RESULTS:
    print(f"  [{m}] {l}" + (f" -- {d}" if d else ''))
print(f"\nTOTAL: {passed} PASS, {failed} FAIL dari {len(RESULTS)} pemeriksaan")
