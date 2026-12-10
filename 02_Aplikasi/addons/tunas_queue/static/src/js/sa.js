(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const STATE_LABEL = {
    waiting: "Menunggu", called: "Dipanggil", in_progress: "Dilayani",
    finished: "Selesai", gate_out: "Gate Out", no_show: "No Show",
    cancelled: "Batal", not_served: "Tidak Terlayani",
  };
  let lastData = null;

  function post(payload) {
    return fetch("/queue/sa/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).then(function (r) { return r.json(); });
  }

  function showError(msg) {
    const el = $("tq-sa-error");
    el.textContent = msg || "";
    el.hidden = !msg;
  }

  function chip(state) {
    const s = document.createElement("span");
    s.className = "tq-chip " + state;
    s.textContent = STATE_LABEL[state] || state;
    return s;
  }

  function ticketRow(t, actions) {
    const li = document.createElement("li");
    const num = document.createElement("span");
    num.className = "num"; num.textContent = t.number;
    const who = document.createElement("span");
    who.className = "who";
    const b = document.createElement("b"); b.textContent = t.nopol + " · " + (t.vehicle || "Kendaraan");
    const small = document.createElement("small");
    small.textContent = (t.customer || "—") + " · " + t.type.replace("_", "-") + " · tunggu " + t.wait_min + " mnt";
    who.appendChild(b); who.appendChild(small);
    li.appendChild(num); li.appendChild(who); li.appendChild(chip(t.state));
    if (actions) {
      const wrap = document.createElement("span");
      wrap.className = "tq-ticket-actions";
      actions.forEach(function (a) {
        const btn = document.createElement("button");
        btn.className = "tq-btn tq-btn-ghost tq-btn-sm";
        if (a.primary) btn.className = "tq-btn tq-btn-dark tq-btn-sm";
        btn.textContent = a.label;
        btn.addEventListener("click", a.handler);
        wrap.appendChild(btn);
      });
      li.appendChild(wrap);
    }
    return li;
  }

  function render(data) {
    lastData = data;
    $("tq-sa-me").textContent = data.me.name;
    $("tq-sa-counter").textContent = data.me.counter || (data.me.is_advisor ? "" : "belum terdaftar sebagai SA");
    $("tq-kpi-waiting").textContent = data.kpi.waiting;
    $("tq-kpi-booking").textContent = "Booking " + data.kpi.booking;
    $("tq-kpi-called").textContent = data.kpi.called;
    $("tq-kpi-progress").textContent = data.kpi.in_progress;
    $("tq-kpi-done").textContent = data.kpi.done_today;

    // next candidates
    const next = $("tq-sa-next");
    next.innerHTML = "";
    const candidates = data.waiting.slice(0, 2);
    if (candidates.length) {
      candidates.forEach(function (t) {
        const div = document.createElement("div");
        div.className = "tq-candidate" + (t.type === "non_booking" ? " non" : "");
        const b = document.createElement("b"); b.textContent = t.number;
        const s = document.createElement("span"); s.textContent = t.nopol + " · " + (t.customer || "—");
        const e = document.createElement("em");
        e.textContent = (t.type === "booking" ? "BOOKING" : "NON-BOOKING") + " · tunggu " + t.wait_min + " mnt";
        div.appendChild(b); div.appendChild(s); div.appendChild(e);
        const btn = document.createElement("button");
        btn.className = "tq-btn tq-btn-ghost tq-btn-sm";
        btn.textContent = "Panggil nomor ini";
        btn.addEventListener("click", function () { act("call", t.id); });
        div.appendChild(btn);
        next.appendChild(div);
      });
    } else {
      next.innerHTML = '<p class="tq-muted">Belum ada antrian menunggu.</p>';
    }

    // mine
    const mine = $("tq-sa-mine"); mine.innerHTML = "";
    $("tq-sa-mine-count").textContent = data.mine.length + " tiket";
    data.mine.forEach(function (t) {
      let actions = [];
      if (t.state === "called") {
        actions.push({ label: "Mulai Layani", primary: true, handler: function () { act("start", t.id); } });
        actions.push({ label: "Panggil Ulang", handler: function () { act("repeat", t.id); } });
        actions.push({ label: "Tidak Hadir", handler: function () { act("no_show", t.id); } });
        actions.push({ label: "Transfer", handler: function () { transfer(t.id); } });
      } else if (t.state === "in_progress") {
        actions.push({ label: "Selesai", primary: true, handler: function () { act("finish", t.id); } });
        actions.push({ label: "Counter Call", handler: function () { act("counter_call", t.id); } });
        actions.push({ label: "Transfer", handler: function () { transfer(t.id); } });
      }
      mine.appendChild(ticketRow(t, actions));
    });
    if (!data.mine.length) mine.innerHTML = '<li class="tq-empty">Belum ada tiket yang Anda pegang.</li>';

    // waiting
    const waiting = $("tq-sa-waiting"); waiting.innerHTML = "";
    data.waiting.forEach(function (t) {
      waiting.appendChild(ticketRow(t, [
        { label: "Panggil", handler: function () { act("call", t.id); } },
        { label: "Batal", handler: function () { cancel(t.id); } },
      ]));
    });
    if (!data.waiting.length) waiting.innerHTML = '<li class="tq-empty">Antrian kosong.</li>';

    // recent
    const recent = $("tq-sa-recent"); recent.innerHTML = "";
    data.recent.forEach(function (r) {
      const li = document.createElement("li");
      const b = document.createElement("b"); b.textContent = r.number;
      const span = document.createElement("span");
      span.textContent = r.nopol + " · " + r.type + " · " + r.at + " · " + (r.advisor || "");
      li.appendChild(b); li.appendChild(span);
      recent.appendChild(li);
    });
  }

  function load() {
    fetch("/queue/sa/data", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (!res.ok) { showError(res.error || "Gagal memuat data."); return; }
        render(res);
        const conn = $("tq-conn"); conn.textContent = "terhubung · " + res.branch;
      })
      .catch(function () {
        const conn = $("tq-conn"); conn.textContent = "koneksi terputus";
      });
  }

  function act(action, id, extra) {
    showError("");
    post(Object.assign({ action: action, ticket_id: id }, extra || {}))
      .then(function (res) {
        if (!res.ok) { showError(res.error || "Aksi gagal."); return; }
        load();
      })
      .catch(function () { showError("Koneksi terputus."); });
  }

  function cancel(id) {
    const reason = window.prompt("Alasan pembatalan (wajib):", "Customer pulang");
    if (reason === null) return;
    act("cancel", id, { reason: reason });
  }

  function transfer(id) {
    const advisors = (lastData && lastData.advisors) || [];
    if (!advisors.length) { showError("Belum ada SA lain pada cabang ini."); return; }
    const lines = advisors.map(function (a) { return a.id + " = " + a.name + (a.counter ? " (" + a.counter + ")" : ""); });
    const raw = window.prompt("Transfer ke SA (masukkan ID):\n" + lines.join("\n"), String(advisors[0].id));
    if (raw === null) return;
    act("transfer", id, { advisor_id: parseInt(raw, 10) });
  }

  $("tq-sa-call-next").addEventListener("click", function () { act("call_next", null); });
  document.addEventListener("visibilitychange", function () { if (!document.hidden) load(); });
  load();
  setInterval(load, 5000);
})();
