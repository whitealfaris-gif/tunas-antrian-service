(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const input = $("tq-sec-nopol"), btn = $("tq-sec-submit");
  const err = $("tq-sec-error"), result = $("tq-sec-result");
  const list = $("tq-sec-list"), count = $("tq-sec-count");
  const STATE_LABEL = {
    waiting: "Menunggu", called: "Dipanggil", in_progress: "Dilayani",
    finished: "Selesai", gate_out: "Gate Out", no_show: "No Show",
    cancelled: "Batal", not_served: "Tidak Terlayani",
  };

  function post(url, payload) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
    }).then(function (r) { return r.json(); });
  }

  function showError(msg) {
    err.textContent = msg;
    err.hidden = !msg;
  }

  function renderResult(t, duplicate) {
    const head = $("tq-sec-result-head");
    head.className = "tq-result-head";
    if (duplicate) {
      head.textContent = "Nomor polisi sudah check-in";
      head.classList.add("is-new");
    } else if (t.type === "booking") {
      head.textContent = "Booking ditemukan · " + (t.number || "");
    } else {
      head.textContent = t.customer_type === "new" ? "Customer Baru · Non-Booking" : "Non-Booking";
      head.classList.add("is-non");
    }
    $("tq-sec-number").textContent = t.number;
    $("tq-sec-nopol-out").textContent = t.nopol;
    $("tq-sec-vehicle").textContent = t.vehicle || "—";
    $("tq-sec-customer").textContent = t.customer || "Data dilengkapi SA";
    $("tq-sec-time").textContent = t.checkin;
    result.hidden = false;
  }

  function checkin() {
    const nopol = (input.value || "").trim();
    if (!nopol) { showError("Nomor polisi wajib diisi."); input.focus(); return; }
    showError("");
    btn.disabled = true; btn.textContent = "Memeriksa…";
    post("/queue/security/checkin", { nopol: nopol })
      .then(function (res) {
        if (!res.ok) { showError(res.error || "Check-in gagal."); return; }
        renderResult(res.ticket, res.duplicate);
        if (res.message) showError(res.message);
        input.value = "";
        refresh();
      })
      .catch(function () { showError("Koneksi ke server terputus."); })
      .finally(function () {
        btn.disabled = false; btn.textContent = "Cek Booking & Ambil Nomor";
      });
  }

  function refresh() {
    fetch("/queue/security/list", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (!res.ok) return;
        list.innerHTML = "";
        count.textContent = res.tickets.length + " tiket";
        res.tickets.forEach(function (t) {
          const li = document.createElement("li");
          const actions = document.createElement("span");
          actions.className = "tq-ticket-actions";
          if (t.state === "waiting") {
            const b = document.createElement("button");
            b.className = "tq-btn tq-btn-ghost tq-btn-sm";
            b.textContent = "Koreksi";
            b.addEventListener("click", function () { edit(t); });
            actions.appendChild(b);
          }
          if (t.state === "finished" && t.customer_type === "retail") {
            const g = document.createElement("button");
            g.className = "tq-btn tq-btn-dark tq-btn-sm";
            g.textContent = "Gate Pass";
            g.addEventListener("click", function () { openGatePass(t.id); });
            actions.appendChild(g);
          }
          li.innerHTML =
            '<span class="num"></span>' +
            '<span class="who"><b></b><small></small></span>' +
            '<span class="tq-chip ' + t.state + '"></span>';
          li.querySelector(".num").textContent = t.number;
          li.querySelector("b").textContent = t.nopol + " · " + (t.vehicle || "Kendaraan");
          li.querySelector("small").textContent = t.customer + " · " + t.checkin;
          li.querySelector(".tq-chip").textContent = STATE_LABEL[t.state] || t.state;
          li.appendChild(actions);
          list.appendChild(li);
        });
        if (!res.tickets.length) {
          const li = document.createElement("li");
          li.className = "tq-empty";
          li.textContent = "Belum ada check-in hari ini.";
          list.appendChild(li);
        }
      });
  }

  function edit(t) {
    const nopol = window.prompt("Nomor polisi yang benar:", t.nopol);
    if (nopol === null) return;
    const reason = window.prompt("Alasan koreksi (wajib):", "Salah ketik");
    if (reason === null) return;
    post("/queue/security/edit", { ticket_id: t.id, nopol: nopol, reason: reason })
      .then(function (res) {
        if (!res.ok) { showError(res.error || "Koreksi gagal."); return; }
        refresh();
      })
      .catch(function () { showError("Koneksi terputus."); });
  }

  function openGatePass(ticketId) {
    fetch("/queue/security/gate-pass-data/" + ticketId, { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (!res.ok) { showError(res.error || "Gate pass belum tersedia."); return; }
        window.open(res.gate_pass_url, "_blank");
      })
      .catch(function () { showError("Koneksi terputus."); });
  }

  function checkout() {
    const nopol = ($("tq-out-nopol").value || "").trim();
    const paid = $("tq-out-paid").checked;
    const outErr = $("tq-out-error");
    outErr.hidden = true;
    post("/queue/security/checkout", { nopol: nopol, paid: paid })
      .then(function (res) {
        if (!res.ok) { outErr.textContent = res.error || "Check out gagal."; outErr.hidden = false; return; }
        outErr.hidden = true;
        $("tq-out-nopol").value = "";
        $("tq-out-paid").checked = false;
        refresh();
        window.alert("Gate Out berhasil: " + res.ticket.number);
      })
      .catch(function () { outErr.textContent = "Koneksi terputus."; outErr.hidden = false; });
  }

  btn.addEventListener("click", checkin);
  input.addEventListener("keydown", function (e) { if (e.key === "Enter") checkin(); });
  $("tq-sec-new").addEventListener("click", function () {
    result.hidden = true; input.value = ""; input.focus();
  });
  $("tq-out-submit").addEventListener("click", checkout);
  refresh();
  setInterval(refresh, 5000);
})();
