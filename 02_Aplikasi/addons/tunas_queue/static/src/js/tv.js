(function () {
  "use strict";
  const token = document.body.dataset.token || "";
  const $ = (id) => document.getElementById(id);
  const clock = $("tq-clock"), dateEl = $("tq-date"), conn = $("tq-conn");
  const els = {
    number: $("tq-now-number"), plate: $("tq-now-plate"), customer: $("tq-now-customer"),
    counter: $("tq-now-counter"), booking: $("tq-list-booking"), non: $("tq-list-non"),
    countB: $("tq-count-booking"), countN: $("tq-count-non"),
  };
  const NL = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
  const BL = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];
  let audioEnabled = false;
  let seen = new Set();
  let queue = [];
  let speaking = false;

  function tick() {
    const d = new Date();
    clock.textContent = String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
    dateEl.textContent = NL[d.getDay()] + ", " + d.getDate() + " " + BL[d.getMonth()] + " " + d.getFullYear();
  }
  setInterval(tick, 1000); tick();

  function renderList(el, items) {
    el.innerHTML = "";
    (items || []).forEach(function (t) {
      const li = document.createElement("li");
      li.innerHTML = "<b></b><span></span><small></small>";
      li.querySelector("b").textContent = t.number;
      li.querySelector("span").textContent = t.plate;
      li.querySelector("small").textContent = "menunggu " + Math.round(t.wait_min) + " mnt";
      el.appendChild(li);
    });
    if (!items || !items.length) {
      const li = document.createElement("li");
      li.className = "tq-empty";
      li.textContent = "Belum ada antrian menunggu";
      el.appendChild(li);
    }
  }

  function render(data) {
    const now = data.now_serving;
    if (now) {
      els.number.textContent = now.number;
      els.plate.textContent = now.plate;
      els.customer.textContent = now.advisor ? "Service Advisor: " + now.advisor : "";
      els.counter.textContent = now.counter ? "Silakan menuju " + now.counter : "";
    } else {
      els.number.textContent = "—";
      els.plate.textContent = "Menunggu panggilan";
      els.customer.textContent = "";
      els.counter.textContent = "";
    }
    renderList(els.booking, data.waiting.booking);
    renderList(els.non, data.waiting.non_booking);
    els.countB.textContent = data.counts.booking + " menunggu";
    els.countN.textContent = data.counts.non_booking + " menunggu";
    (data.announcements || []).forEach(function (a) {
      if (!seen.has(a.id)) {
        seen.add(a.id);
        queue.push(a);
      }
    });
    if (audioEnabled) speakNext();
    conn.textContent = "terhubung · " + (data.branch || "");
    conn.classList.remove("is-off");
  }

  function speakNext() {
    if (speaking || !queue.length) return;
    const item = queue.shift();
    const finish = function () {
      speaking = false;
      fetch("/queue/tv/ack?token=" + encodeURIComponent(token), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids: [item.id] }),
      }).catch(function () {});
      speakNext();
    };
    if (!("speechSynthesis" in window) || !item.speech) {
      setTimeout(finish, 800);
      return;
    }
    speaking = true;
    const u = new SpeechSynthesisUtterance(item.speech);
    u.lang = "id-ID";
    u.rate = 0.92;
    u.pitch = 1;
    const voices = window.speechSynthesis.getVoices();
    const idVoice = voices.find(function (v) { return (v.lang || "").toLowerCase().indexOf("id") === 0; });
    if (idVoice) u.voice = idVoice;
    u.onend = finish;
    u.onerror = finish;
    window.speechSynthesis.speak(u);
  }

  function poll() {
    fetch("/queue/tv/data?token=" + encodeURIComponent(token), { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.ok) render(data);
        else { conn.textContent = "token tidak valid"; conn.classList.add("is-off"); }
      })
      .catch(function () {
        conn.textContent = "koneksi terputus";
        conn.classList.add("is-off");
      });
  }

  const overlay = $("tq-audio-overlay");
  $("tq-audio-enable").addEventListener("click", function () {
    audioEnabled = true;
    overlay.classList.add("hidden");
    if ("speechSynthesis" in window) {
      const warm = new SpeechSynthesisUtterance(" ");
      warm.lang = "id-ID";
      window.speechSynthesis.speak(warm);
    }
    speakNext();
  });

  poll();
  setInterval(poll, 3000);
})();
