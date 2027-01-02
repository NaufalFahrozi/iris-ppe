// Kerangka layar IRIS (mengikuti d/iris.js): header navigasi, tab status keras, pemilih keadaan simulasi,
// menu sumber data, SSE, dan watchdog layar berhenti diperbarui.
import { duration, html, sync, text } from "./dom.js";
import { createLive } from "./live.js";
import { createModel } from "./model.js";
import { createRecap } from "./recap.js";

const FROZEN_MS = 5000;
const REPORTS = [["rekap", "Rekap K3", "Rekap K3"], ["model", "Model", "Model"]];
const SHORT_SCENE = {
  auto: "Simulasi: otomatis",
  kosong: "Simulasi: kosong",
  patuh: "Simulasi: lengkap",
  tanpa_helm: "Simulasi: tanpa helm",
  tanpa_rompi: "Simulasi: tanpa rompi",
  tanpa_apd: "Simulasi: tanpa APD",
  campuran: "Simulasi: 2 orang",
  ramai: "Simulasi: 4 orang",
  gelap: "Simulasi: gelap",
  server: "Simulasi: kamera mati",
  esp32: "Simulasi: alat putus",
};

const MARKUP = `
<div class="screen">
  <header class="kepala">
    <a class="merek" href="?halaman=gate1"><img class="logo" src="/app/static/iris-logo.png" alt="IRIS"></a>
    <nav aria-label="Halaman"></nav>
    <div class="kanan">
      <label class="tinjau" hidden><span class="sr">Keadaan simulasi</span><select id="pilih-adegan"></select></label>
      <span class="status"><span class="lebar"></span><span class="sempit"></span></span>
      <button type="button" class="simulasi" popovertarget="iris-menu"></button>
    </div>
    <div id="iris-menu" class="menu" popover>
      <fieldset class="modes"><legend>Sumber data</legend></fieldset>
      <fieldset class="kameras" hidden><legend>Kamera</legend><div class="kamera-titik"></div><p class="kamera-kosong" hidden></p></fieldset>
      <fieldset class="scenes"><legend>Keadaan simulasi</legend></fieldset>
      <p class="menu-note"></p>
    </div>
  </header>
  <div class="utama"></div>
  <div class="frozen" role="alert" hidden>
    <b>Layar ini berhenti diperbarui</b>
    <span>Dashboard terputus dari servernya. Lihat langsung ke gerbang sampai tulisan ini hilang.</span>
  </div>
  <p class="toast" role="status" hidden></p>
</div>`;

// @font-face di dalam shadow DOM diabaikan browser, jadi font-nya didaftarkan ke dokumen.
async function loadFont() {
  const font = new FontFace("Iris", 'url("/iris/ui/huruf/instrument-sans.woff2")', { weight: "400 700" });
  document.fonts.add(await font.load());
}

export async function mount(host) {
  const link = document.createElement("link");
  Object.assign(link, { rel: "stylesheet", href: "/iris/ui/style.css" });
  const styled = new Promise((done) => { link.onload = link.onerror = done; });
  host.append(link);
  const config = await (await fetch("/iris/config")).json();
  await Promise.all([styled, loadFont().catch(() => {})]);
  const screen = html(MARKUP);
  host.append(screen);
  return start(screen, config, host);
}

function start(root, config, host) {
  const $ = (sel) => root.querySelector(sel);
  const query = new URLSearchParams(location.search);
  const pages = [...config.nodes.map((n) => [n.id, n.short === "Zona A" ? "Zona" : n.short, n.title]), ...REPORTS];
  const isNode = (p) => config.nodes.some((n) => n.id === p);
  const find = (v) => pages.find(([id, short, title]) => id === v || short === v || title === v)?.[0];

  let page = find(query.get("halaman"));
  let mode = config.control && ["live", "sim"].includes(query.get("sumber")) ? query.get("sumber") : config.mode;
  let chosen = !!page;
  let node = isNode(page) ? page : config.nodes[0].id;
  let stream = null;
  let last = Date.now();
  let toastTimer = 0;
  let latest = null;
  let cameras = null;  // kamera yang tercolok; null = belum pernah ditanyakan
  let camerasTimer = 0;
  let camerasFocus = null;  // titik yang pilihannya langsung disorot begitu daftarnya tampil
  page ??= node;

  // Mode rekam video: ?rekam=1 menyembunyikan logo di semua halaman sampai dibuka dengan ?rekam=0.
  const rekamParam = query.get("rekam");
  if (rekamParam !== null) {
    try { localStorage.setItem("iris-rekam", rekamParam); } catch {}
  }
  const rekam = (() => {
    if (rekamParam !== null) return rekamParam === "1";
    try { return localStorage.getItem("iris-rekam") === "1"; } catch { return false; }
  })();
  $(".merek").hidden = rekam;

  const send = async (path, body) => {
    const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).catch(() => null);
    return res ? (await res.json().catch(() => ({}))).ok === true : false;
  };

  const chooseCamera = async (target, camera) => {
    const res = await fetch("/iris/camera", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ node: target, camera }) }).catch(() => null);
    const answer = res ? await res.json().catch(() => ({})) : {};
    if (!answer.ok) {
      toast(answer.why ?? "Kameranya belum bisa diganti. Coba lagi.");
      for (const sel of root.querySelectorAll(".kamera-titik select")) delete sel.dataset.now;  // kembalikan ke keadaan server
    }
    loadCameras();
    return answer.ok === true;
  };

  const actions = {
    host,
    control: config.control,
    ranges: config.ranges,
    nodes: config.nodes,
    rekam,
    mode: () => mode,
    chooseCamera,
    async move(target) {
      const res = await fetch("/iris/move", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ node: target }) }).catch(() => null);
      const answer = res ? await res.json().catch(() => ({})) : {};
      if (!answer.ok || answer.why) toast(answer.why ?? "Alatnya belum bisa dipindah. Coba lagi.");
      return answer.ok === true;
    },
    openCameras(target) {
      camerasFocus = target;
      $("#iris-menu").showPopover();
    },
    go: (p) => { chosen = true; show(p); },
    async reset(target) {
      const ok = await send("/iris/reset", { node: target, mode });
      if (!ok) toast("Bunyi belum didiamkan, alatnya belum tersambung.");
      return ok;
    },
    toast,
  };

  const live = createLive(actions);
  const recap = createRecap(actions);
  const model = createModel(actions);
  $(".utama").append(live.root, recap.root, model.root);

  $(".merek").addEventListener("click", (e) => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault();
    actions.go(config.nodes[0].id);
  });

  sync($("nav"), pages, () => html(`<a><span class="tab-nama"></span><small class="tab-ket" hidden></small></a>`), (el, [id, short]) => {
    text(el.querySelector(".tab-nama"), short);
    el.href = `?halaman=${id}`;
    el.dataset.page = id;
    el.addEventListener("click", (e) => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
      e.preventDefault();
      actions.go(id);
    });
  });

  buildControls();
  $("#iris-menu").addEventListener("toggle", (e) => {
    clearInterval(camerasTimer);
    if (e.newState !== "open") camerasFocus = null;
    if (e.newState !== "open" || !config.control) return;
    if (cameras) renderCameras();
    loadCameras();
    camerasTimer = setInterval(loadCameras, 2500);
  });

  const scene = query.get("adegan");
  if (scene && mode === "sim" && config.control) send("/iris/scene", { scene });
  const watchdog = setInterval(() => { $(".frozen").hidden = Date.now() - last < FROZEN_MS; }, 500);
  show(page);

  return () => {
    clearInterval(watchdog);
    clearInterval(camerasTimer);
    stream?.close();
    live.stop();
    recap.stop();
    model.stop();
    root.remove();
  };

  function show(next) {
    page = next;
    if (isNode(page)) node = page;
    root.dataset.page = isNode(page) ? "live" : page;
    for (const a of root.querySelectorAll("nav a")) {
      a.toggleAttribute("aria-current", a.dataset.page === page);
    }
    const url = new URL(location.href);
    url.searchParams.set("halaman", page);
    if (mode === config.mode) url.searchParams.delete("sumber");
    else url.searchParams.set("sumber", mode);
    history.replaceState(history.state, "", url);

    syncControls();
    if (latest) updateHeader(latest);
    if (!isNode(page)) live.pause();
    else if (latest?.node === page) live.update(latest);  // jangan perlihatkan keadaan saat halaman ini ditinggalkan
    recap.active(page === "rekap");
    model.active(page === "model");
    listen();
  }

  function listen() {
    const url = `/iris/stream?node=${node}&mode=${mode}`;
    if (stream?.address === url) return;
    stream?.close();
    stream = new EventSource(url);
    stream.address = url;
    stream.onmessage = (e) => {
      last = Date.now();
      $(".frozen").hidden = true;
      receive(JSON.parse(e.data));
    };
  }

  function receive(d) {
    if (!chosen && !d.points.find((p) => p.node === node)?.alive) {
      const alive = d.points.find((p) => p.alive);
      if (alive) return show(alive.node);
    }
    latest = d;
    updateHeader(d);
    if (isNode(page) && d.node === page) live.update(d);
  }

  function updateHeader(d) {
    const simBtn = $(".simulasi");
    // Di halaman Model angkanya hasil uji asli; yang simulasi cuma keadaan gerbang dan zona di tab.
    text(simBtn, d.sim ? (page === "model" ? "Status simulasi" : "Data simulasi") : "Kamera dan data");
    simBtn.hidden = !d.sim && !config.control;

    const h = d.log_error ? { tone: "bad", text: "events.csv terkunci, tutup Excel" } : d.health;
    const statusEl = $(".status");
    statusEl.classList.toggle("putus", h.tone === "bad");
    statusEl.classList.toggle("tunggu", h.tone === "wait");
    text(statusEl.querySelector(".lebar"), h.tone === "ok" && !isNode(page) ? d.online : h.text);
    text(statusEl.querySelector(".sempit"), shortStatus(d, h));

    // Seperti d/iris.js: alarm, peringatan, dan kamera mati / putus mengisi tab penuh di halaman lain.
    for (const p of d.points) {
      const tab = root.querySelector(`nav a[data-page="${p.node}"]`);
      if (!tab) continue;
      const here = p.node === page;
      const ket = tab.querySelector(".tab-ket");
      const stateText = formatPointLabel(p);
      const loudClass = !here && p.seen ? loudTabClass(p) : "";

      tab.className = loudClass;
      ket.hidden = here;
      if (!here) text(ket, p.seen ? stateText : "belum ada data");
    }

    renderCameras();

    const sel = $("#pilih-adegan");
    if (d.scene && sel.value !== d.scene) sel.value = d.scene;
    for (const input of root.querySelectorAll(".scenes input")) {
      input.checked = input.value === d.scene;
    }
  }

  function buildControls() {
    const sel = $("#pilih-adegan");
    for (const [value, label] of Object.entries(config.scenes)) {
      const opt = document.createElement("option");
      opt.value = value;
      text(opt, SHORT_SCENE[value] || `Simulasi: ${label.toLowerCase()}`);
      sel.append(opt);
    }
    sel.addEventListener("change", () => send("/iris/scene", { scene: sel.value }));

    const choice = (name, value, label) => {
      const el = html(`<label><input type="radio"><span></span></label>`);
      const input = el.querySelector("input");
      Object.assign(input, { name, value });
      text(el.querySelector("span"), label);
      return el;
    };
    for (const [value, label] of [["live", "Kamera dan alat asli"], ["sim", "Simulasi"]]) {
      const el = choice("iris-mode", value, label);
      el.querySelector("input").checked = value === mode;
      el.addEventListener("change", () => {
        mode = value;
        syncControls();
        show(page);
        recap.refresh();
        model.refresh();
      });
      $(".modes").append(el);
    }
    for (const [value, label] of Object.entries(config.scenes)) {
      const el = choice("iris-scene", value, label);
      el.addEventListener("change", () => send("/iris/scene", { scene: value }));
      $(".scenes").append(el);
    }
    syncControls();
  }

  // Kamera tiap titik. Daftarnya ditanyakan hanya selama menunya terbuka, supaya kamera yang baru dicolok langsung muncul.
  async function loadCameras() {
    const res = await fetch("/iris/cameras").catch(() => null);
    if (res?.ok) cameras = (await res.json()).cameras;
    renderCameras();
  }

  function renderCameras() {
    const inputs = latest?.inputs ?? [];
    $(".kameras").hidden = mode !== "live" || !config.control || !inputs.length;
    if ($(".kameras").hidden || !cameras) return;
    const title = (id) => config.nodes.find((n) => n.id === id)?.title ?? id;
    sync($(".kamera-titik"), inputs, () => {
      const el = html(`<div class="titik"><label><span></span><select></select></label><p></p><button type="button" class="taut ulang" hidden>Coba lagi</button></div>`);
      const sel = el.querySelector("select");
      sel.addEventListener("change", () => chooseCamera(sel.dataset.node, sel.value || null));
      el.querySelector(".ulang").addEventListener("click", () => chooseCamera(sel.dataset.node, sel.value || null));
      return el;
    }, (el, input) => {
      const sel = el.querySelector("select");
      sel.dataset.node = input.node;
      text(el.querySelector("label span"), title(input.node));
      const items = [{ name: "", label: "Mati" }, ...cameras.map((c) => {
        const other = c.used_by && c.used_by !== input.node ? c.used_by : null;
        return { name: c.name, label: other ? `${c.name} (dipakai ${title(other)})` : c.name, off: !!other };
      })];
      if (input.camera && !items.some((i) => i.name === input.camera)) items.push({ name: input.camera, label: `${input.camera} (tidak tercolok)` });
      // Pilihan yang sedang dibuka jangan dibangun ulang kalau isinya sama: daftarnya akan tertutup sendiri
      sync(sel, items, () => document.createElement("option"), (opt, i) => {
        text(opt, i.label);
        if (opt.value !== i.name || !opt.hasAttribute("value")) opt.value = i.name;
        if (opt.disabled !== !!i.off) opt.disabled = !!i.off;
      });
      // Nilainya disamakan lagi hanya kalau server atau daftarnya berubah, supaya pilihan yang baru diklik tidak meloncat
      const now = input.camera ?? "";
      const key = JSON.stringify([now, items.map((i) => i.name)]);
      if (sel.dataset.now !== key) { sel.dataset.now = key; sel.value = now; }
      const say = el.querySelector("p");
      say.className = input.tone;
      say.hidden = input.state === "mati";
      text(say, input.text);
      el.querySelector(".ulang").hidden = input.tone !== "bad";
    });
    if (camerasFocus) {
      root.querySelector(`.kamera-titik select[data-node="${camerasFocus}"]`)?.focus();
      camerasFocus = null;
    }
    const none = $(".kamera-kosong");
    none.hidden = cameras.length > 0;
    text(none, "Tidak ada kamera yang terbaca di laptop ini. Colokkan webcam, atau sambungkan HP sebagai webcam.");
  }

  function syncControls() {
    $(".tinjau").hidden = !(mode === "sim" && config.control && isNode(page));
    $(".modes").hidden = !config.control;
    $(".scenes").hidden = mode !== "sim" || !config.control;
    text(
      $(".menu-note"),
      mode === "sim"
        ? "Semua angka di layar dibuat oleh laptop ini, bukan dari kamera."
        : config.control
          ? "Menutup halaman ini tidak mematikan kamera. Pilih Mati untuk mematikannya."
          : "Dibuka dari perangkat lain: hanya bisa dilihat.",
    );
  }

  function toast(message) {
    const el = $(".toast");
    text(el, message);
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 5000);
  }
}

function shortStatus(d, h) {
  if (d.log_error) return "CSV terkunci";
  if (h.tone === "ok") return "Semua tersambung";
  if (h.tone === "wait") return "Menyambung";
  const deadCam = (d.points || []).filter((p) => p.tone === "fault").map((p) => (p.mode === "gate" ? "gerbang" : "zona"));
  if (deadCam.length) return `Kamera ${deadCam.join(" & ")} mati`;
  if (/broker/i.test(h.text)) return "Broker putus";
  if (/alat/i.test(h.text)) return "Alat putus";
  return h.text;
}

function loudTabClass(p) {
  const low = (p.label || "").toLowerCase();
  if (p.mode === "zone" && low === "alarm") return "keras";
  if (low === "peringatan" || low === "gelap") return "keras kuning";
  if (p.tone === "fault" || p.tone === "off") return "keras gangguan";
  return "";
}

function formatPointLabel(p) {
  const low = (p.label || "").toLowerCase();
  if (p.mode === "gate" && low === "ditolak") return "terkunci";
  if (p.mode === "gate" && low === "menunggu") return "kosong";
  if (p.mode === "zone" && p.seconds > 0 && (low === "alarm" || low === "peringatan")) {
    return `${low} ${duration(p.seconds, true)}`;
  }
  return low || "belum ada data";
}
