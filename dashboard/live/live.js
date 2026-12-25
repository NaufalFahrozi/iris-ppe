// Tampilan langsung IRIS (komponen Streamlit v2). Dipanggil ulang tiap ada data baru dari view.py.
// DOM dibuat sekali lalu ditambal di tempat, jadi tidak ada kedip dan transisi tetap mulus.
// Semua teks dari MQTT masuk lewat textContent, tidak pernah lewat innerHTML (brokernya publik).

const views = new WeakMap();
const FROZEN_MS = 5000;

export default function ({ data, parentElement, setTriggerValue }) {
  let view = views.get(parentElement);
  if (!view) {
    view = createView(parentElement);
    views.set(parentElement, view);
  }
  view.onReset = (node) => setTriggerValue("reset", node);
  view.update(data);
  return () => {
    view.destroy();
    views.delete(parentElement);
  };
}

function createView(root) {
  const $ = (sel) => root.querySelector(sel);
  const stage = $(".stage");
  let node = null, lastUpdate = Date.now();
  const view = { onReset: () => {} };
  const preview = createPreview($(".view canvas"), (on) => stage.classList.toggle("previewing", on));

  const reset = $(".reset");
  reset.addEventListener("click", () => view.onReset(node));
  const watchdog = setInterval(() => { $(".frozen").hidden = Date.now() - lastUpdate < FROZEN_MS; }, 500);

  view.update = (d) => {
    lastUpdate = Date.now();
    $(".frozen").hidden = true;
    node = d.node;
    stage.dataset.mode = d.mode;
    stage.classList.toggle("simmed", d.sim);
    $(".simstrip").hidden = !d.sim;
    board(d);
    camera(d.camera);
    explain(d.explain);
    model(d.model);
    reset.hidden = !!d.read_only;
    device(d.device, d.board.can_reset);
    foot(d);
    preview.watch(d.camera.ports, d.node);
  };
  view.destroy = () => { clearInterval(watchdog); preview.stop(); };
  return view;

  function board({ board: b, gate, zone, mode }) {
    $(".board").dataset.tone = b.tone;
    text($("h1"), b.title);
    text($(".reason"), b.reason);
    text($(".detail"), b.detail);
    for (const [item, name] of [["helmet", "Helm"], ["vest", "Rompi"]]) {
      const el = $(`.sign[data-item="${item}"]`);
      el.dataset.is = b.ppe[item];
      text(el.querySelector("figcaption"), name + { ok: " dipakai", missing: " tidak ada", unknown: "" }[b.ppe[item]]);
    }
    if (mode === "gate") {
      const pos = gate.position === "open" ? "open" : gate.position ? "closed" : "unknown";
      $(".act-gate").dataset.gate = pos;
      $(".act-gate svg").setAttribute("aria-label", { open: "Palang terbuka", closed: "Palang tertutup", unknown: "Posisi palang tidak diketahui" }[pos]);
      return;
    }
    // Rel 0..(alarm + 2 detik); jarum berhenti di ujung kalau pelanggarannya lebih lama
    const max = zone.alarm + 2, s = zone.seconds, act = $(".act-zone");
    act.classList.toggle("zone-unknown", !zone.known);
    text($(".timer b"), zone.known ? s.toFixed(s < 100 ? 1 : 0).replace(".", ",") : "–");
    text($(".timer span"), "detik tanpa APD lengkap");
    const at = zone.known ? Math.min(s / max, 1) : 0;
    $(".fill").style.transform = `scaleX(${at})`;
    $(".needle").style.transform = `translateX(${at * $(".rail").clientWidth}px)`;
    $(".t1").style.left = `${(100 * zone.warn) / max}%`;
    $(".t2").style.left = `${(100 * zone.alarm) / max}%`;
    text($(".m1"), `Peringatan ${zone.warn} s`); $(".m1").style.left = `${(100 * zone.warn) / max}%`;
    text($(".m2"), `Alarm ${zone.alarm} s`); $(".m2").style.left = `${(100 * zone.alarm) / max}%`;
  }

  function camera(c) {
    sync($(".people"), c.people, makePerson, (el, p) => {
      el.querySelector(".helmet").classList.toggle("lacks", !p.helmet);
      el.querySelector(".vest").classList.toggle("lacks", !p.vest);
      text(el.querySelector("b"), p.label);
      text(el.querySelector("span"), `Orang ${p.id ?? "?"}${p.violation ? `, ${p.violation}` : ""}`);
    });
    $(".people").hidden = !c.people.length;
    $(".nobody").hidden = !!c.people.length;
    text($(".nobody p"), c.live ? "Tidak ada orang di area" : "Belum ada data dari kamera");
    text($(".f-count"), c.live ? String(c.count) : "–");
    text($(".f-light"), c.light ?? "belum ada data");
  }

  function explain(e) {
    $(".explain").classList.toggle("noexplain", !e.rows.length);
    $(".explain").style.setProperty("--zero", `${e.zero * 100}%`);
    text($(".for"), e.for || `${e.total} angka per orang`);
    sync($(".rows"), e.rows, () => html(`<div class="row"><p class="lab"><span></span><em></em></p><p class="num"></p><div class="bar"><i class="con"></i><i class="pro"></i></div></div>`), (el, r) => {
      text(el.querySelector(".lab span"), r.label);
      text(el.querySelector(".lab em"), r.value);
      text(el.querySelector(".num"), r.text);
      el.querySelector(".pro").style.transform = `scaleX(${r.pro})`;
      el.querySelector(".con").style.transform = `scaleX(${r.con})`;
    });
    text($(".note"), e.note);
    sync($(".fallback ul"), e.groups, () => html(`<li><b></b><span></span></li>`), (el, [name, n, about]) => {
      text(el.querySelector("b"), n);
      text(el.querySelector("span"), `${name}: ${about}`);
    });
  }

  function model(m) {
    text($(".name"), m.name || "scikit-learn");
    text($(".cls"), m.cls ?? "Belum ada data");
    text($(".conf"), m.cls === null ? "" : m.empty ? "Tidak ada orang untuk dinilai" : m.conf === null ? "Keyakinan tidak dikirim" : m.shift || `Yakin ${m.conf}%`);
    sync($(".probs"), m.probs, () => html(`<div class="prob"><span></span><b></b><i></i></div>`), (el, p) => {
      el.classList.toggle("chosen", p.chosen);
      text(el.querySelector("span"), p.label);
      text(el.querySelector("b"), p.p === null ? "" : `${Math.round(p.p * 100)}%`);
      el.querySelector("i").style.setProperty("--p", p.p ?? 0);
    });
    text($(".score"), m.score);
  }

  function device(d, canReset) {
    $(".device").classList.toggle("dead", !d.known);
    if (!d.known) {
      text($(".got"), "Menunggu status lewat MQTT");
      text($(".nodevice"), d.age ?? "Belum ada status dari ESP32");
      return;
    }
    text($(".got"), d.test ? "Mode uji tombol, bukan kamera" : d.received ? `${d.state === "FAULT" ? "Terakhir menerima" : "Menerima"}: ${d.received}` : `State ${d.state}`);
    root.querySelectorAll(".oled p").forEach((p, i) => text(p, d.oled[i] || " "));
    $(".oled").setAttribute("aria-label", `Layar OLED: ${d.oled.filter(Boolean).join(", ")}`);
    root.querySelectorAll(".leds span").forEach((el) => {
      const on = el.dataset.led === d.led;
      el.classList.toggle("on", on);
      el.classList.toggle("blink", on && d.blink);
    });
    $(".o-servo").hidden = !d.servo;
    text($(".o-servo dd"), d.servo ?? "");
    text($(".o-buzzer dd"), d.buzzer);
    reset.disabled = !canReset;
    text($(".age"), `State ${d.state}, ${d.age}`);
  }

  function foot(d) {
    sync($(".ribbon"), d.ribbon, () => document.createElement("span"), (el, r) => {
      el.dataset.t = r.tone;
      el.style.left = `${r.left}%`;
      el.style.width = `${r.width}%`;
      el.title = r.label;
      text(el, r.width >= 8 ? r.label : r.width >= 2.5 ? r.mark : ""); // potongan sempit: tanda, supaya tidak cuma warna
      el.classList.toggle("narrow", r.width < 8);
    });
    sync($(".totals"), d.totals, () => html(`<div><dt></dt><dd></dd></div>`), (el, t) => {
      text(el.querySelector("dt"), t.label);
      text(el.querySelector("dd"), t.value ?? "belum ada data");
      el.querySelector("dd").classList.toggle("none", t.value === null);
    });
    $(".other").hidden = !d.other;
    if (d.other) {
      text($(".other .cap"), d.other.title);
      $(".ostate i").dataset.t = d.other.tone;
      text($(".ostate b"), d.other.label);
      text($(".oreason"), d.other.reason);
    }
  }
}

// Pratinjau kamera dari vision/preview_server.py. Hanya dicoba kalau dashboard dibuka di laptop yang sama.
function createPreview(canvas, onChange) {
  const ctx = canvas.getContext("2d");
  let ports = [], node = "", index = 0, fails = 0, tries = 0, on = false, timer = 0, stopped = false, running = false;
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  const set = (v) => { if (v !== on) { on = v; onChange(v); } };

  function next(delay) {
    clearTimeout(timer);
    if (!stopped && ports.length) timer = setTimeout(load, delay);
    else running = false;
  }
  function load() {
    const img = new Image(), asked = node;
    img.onload = () => {
      if (stopped || asked !== node) return next(0);
      if (canvas.width !== img.naturalWidth || canvas.height !== img.naturalHeight) {
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
      }
      ctx.drawImage(img, 0, 0);
      fails = 0;
      set(true);
      next(80);
    };
    img.onerror = () => {
      fails += 1;
      if (fails >= 4) set(false);
      if (on) return next(250);
      // Server baru menyiapkan gambar setelah diminta sekali, jadi tiap port dicoba dua kali berdekatan
      tries += 1;
      if (tries % 2) return next(400);
      index += 1;
      next(index % ports.length ? 50 : 1500);
    };
    img.src = `http://${location.hostname}:${ports[index % ports.length]}/${node}/frame.jpg?t=${Date.now()}`;
  }
  return {
    watch(newPorts, newNode) {
      if (newNode !== node) { set(false); fails = 0; }
      ports = local ? newPorts : [];
      node = newNode;
      if (!ports.length) set(false);
      else if (!running && !stopped) { running = true; next(0); }
    },
    stop() { stopped = true; clearTimeout(timer); },
  };
}

function makePerson() {
  return html(`<div class="person"><svg viewBox="0 0 150 196" aria-hidden="true">
    <circle class="pbody" cx="75" cy="50" r="25"/><path class="pbody" d="M15 196v-68q0-36 38-40h44q38 4 38 40v68z"/>
    <g class="vest"><path class="gear" d="M46 89l15 0 14 26 14-26 15 0 12 8v99H34V97z"/><path class="band" d="M34 146h82M34 168h82"/></g>
    <g class="helmet"><path class="gear" d="M41 43a34 32 0 0 1 68 0h7a5 5 0 0 1 0 10H34a5 5 0 0 1 0-10z"/><path class="band" d="M67 18v17M83 18v17"/></g>
  </svg><b></b><span></span></div>`);
}

function text(el, value) {
  const v = String(value ?? "");
  if (el.textContent !== v) el.textContent = v;
}
function html(markup) {
  const t = document.createElement("template");
  t.innerHTML = markup.trim();
  return t.content.firstElementChild;
}
// Samakan jumlah anak dengan jumlah data, pakai ulang elemen yang ada
function sync(parent, items, make, patch) {
  while (parent.children.length > items.length) parent.lastElementChild.remove();
  while (parent.children.length < items.length) parent.append(make());
  items.forEach((item, i) => patch(parent.children[i], item));
}
