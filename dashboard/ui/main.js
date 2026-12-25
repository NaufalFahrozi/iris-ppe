// Kerangka layar IRIS: bilah atas, pindah halaman, dan aliran data dari server (dashboard/api.py).
import { html, setMark, sync, text } from "./dom.js";
import { createLive } from "./live.js";
import { createModel } from "./model.js";
import { createRecap } from "./recap.js";

const FROZEN_MS = 5000;
const REPORTS = [["rekap", "Rekap K3", "Rekap"], ["model", "Model", "Model"]];

const MARKUP = `
<div class="screen">
  <header class="top">
    <img class="logo" src="/app/static/iris-logo.png" alt="IRIS">
    <nav aria-label="Halaman"></nav>
    <p class="simulated" hidden><span>Data </span>simulasi</p>
    <p class="health"><i class="m"></i><span></span></p>
    <time class="now"></time>
    <button type="button" class="menu-button" popovertarget="iris-menu" aria-label="Sumber data"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h9M19 8h1M4 16h1M11 16h9"/><circle cx="16" cy="8" r="2.600"/><circle cx="8" cy="16" r="2.600"/></svg></button>
    <div id="iris-menu" class="menu" popover>
      <fieldset class="modes"><legend>Sumber data</legend></fieldset>
      <fieldset class="scenes"><legend>Keadaan simulasi</legend></fieldset>
      <p class="menu-note"></p>
    </div>
  </header>
  <main></main>
  <div class="frozen" role="alert" hidden><b>Layar ini berhenti diperbarui</b><span>Dashboard terputus dari servernya. Lihat langsung ke gerbang sampai tulisan ini hilang.</span></div>
  <p class="toast" role="status" hidden></p>
</div>`;

export async function mount(host) {
  const link = document.createElement("link");
  Object.assign(link, { rel: "stylesheet", href: "/iris/ui/style.css" });
  const styled = new Promise((done) => { link.onload = link.onerror = done; });
  host.append(link);
  const config = await (await fetch("/iris/config")).json();
  await styled;
  const screen = html(MARKUP);
  host.append(screen);
  return start(screen, config);
}

function start(root, config) {
  const $ = (sel) => root.querySelector(sel);
  const query = new URLSearchParams(location.search);
  const pages = [...config.nodes.map((n) => [n.id, n.title, n.short]), ...REPORTS];
  const isNode = (p) => config.nodes.some((n) => n.id === p);
  const find = (v) => pages.find(([id, title]) => id === v || title === v)?.[0];

  let page = find(query.get("halaman")), mode = ["live", "sim"].includes(query.get("sumber")) ? query.get("sumber") : config.mode;
  let chosen = !!page, node = isNode(page) ? page : config.nodes[0].id, stream = null, last = Date.now(), toastTimer = 0;
  page ??= node;

  const send = async (path, body) => {
    const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).catch(() => null);
    return res ? (await res.json().catch(() => ({}))).ok === true : false;
  };
  const actions = {
    control: config.control, ranges: config.ranges, nodes: config.nodes,
    mode: () => mode,
    go: (p) => { chosen = true; show(p); },
    async reset(target) {
      const ok = await send("/iris/reset", { node: target, mode });
      if (!ok) toast("Bunyi belum didiamkan, alatnya belum tersambung.");
      return ok;
    },
    toast,
  };

  const live = createLive(actions), recap = createRecap(actions), model = createModel(actions);
  $("main").append(live.root, recap.root, model.root);

  sync($("nav"), pages, () => html(`<a><i class="m" hidden></i><span class="wide"></span><span class="narrow"></span><b></b></a>`), (el, [id, title, short]) => {
    text(el.querySelector(".wide"), title);
    text(el.querySelector(".narrow"), short);
    el.href = `?halaman=${id}`;
    el.dataset.page = id;
    el.addEventListener("click", (e) => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
      e.preventDefault();
      actions.go(id);
    });
  });
  $("nav").style.setProperty("--nodes", config.nodes.length);
  buildMenu();

  const scene = query.get("adegan");
  if (scene && mode === "sim" && config.control) send("/iris/scene", { scene });
  const watchdog = setInterval(() => { $(".frozen").hidden = Date.now() - last < FROZEN_MS; }, 500);
  show(page);

  return () => {
    clearInterval(watchdog);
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
    for (const a of root.querySelectorAll("nav a")) a.toggleAttribute("aria-current", a.dataset.page === page);
    root.querySelector("nav a[aria-current]")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    const url = new URL(location.href);
    url.searchParams.set("halaman", page);
    if (mode === config.mode) url.searchParams.delete("sumber"); else url.searchParams.set("sumber", mode);
    history.replaceState(history.state, "", url);
    if (!isNode(page)) live.pause();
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
    // Belum ada halaman yang dipilih: ikuti titik yang hidup, misalnya kalau peluncurnya menjalankan mode zona
    if (!chosen && !d.points.find((p) => p.node === node)?.alive) {
      const alive = d.points.find((p) => p.alive);
      if (alive) return show(alive.node);
    }
    header(d);
    if (isNode(page) && d.node === page) live.update(d);
  }

  function header(d) {
    $(".simulated").hidden = !d.sim;
    const h = d.log_error ? { tone: "bad", text: "events.csv terkunci, tutup Excel" } : d.health;
    const el = $(".health");
    el.dataset.tone = h.tone;
    setMark(el.querySelector(".m"), { ok: "ok", wait: "wait" }[h.tone] ?? "warn");
    text(el.querySelector("span"), h.tone === "ok" && !isNode(page) ? d.online : h.text);
    text($(".now"), d.clock);
    // Titik yang tidak sedang dibuka memakai tab-nya sendiri untuk memberi tahu, di halaman mana pun
    for (const p of d.points) {
      const tab = root.querySelector(`nav a[data-page="${p.node}"]`), m = tab.querySelector(".m"), here = p.node === page;
      const loud = !here && ["stop", "warn", "fault", "off"].includes(p.tone) && p.seen;
      tab.dataset.tone = loud ? p.tone : "";
      m.hidden = here || !p.seen;
      setMark(m, p.tone === "stop" ? "warn" : p.tone);  // silang di pil terbaca seperti tombol tutup
      tab.classList.toggle("unseen", !here && !p.seen);
      text(tab.querySelector("b"), loud ? p.label.toLowerCase() : here || p.seen ? "" : "belum ada data");
    }
    for (const input of root.querySelectorAll(".scenes input")) input.checked = input.value === d.scene;
  }

  function buildMenu() {
    const choice = (name, value, label) => {
      const el = html(`<label><input type="radio"><span></span></label>`), input = el.querySelector("input");
      Object.assign(input, { name, value });
      text(el.querySelector("span"), label);
      return el;
    };
    for (const [value, label] of [["live", "Kamera dan alat asli"], ["sim", "Simulasi"]]) {
      const el = choice("iris-mode", value, label);
      el.querySelector("input").checked = value === mode;
      el.addEventListener("change", () => { mode = value; menu(); show(page); recap.refresh(); model.refresh(); });
      $(".modes").append(el);
    }
    for (const [value, label] of Object.entries(config.scenes)) {
      const el = choice("iris-scene", value, label);
      el.addEventListener("change", () => send("/iris/scene", { scene: value }));
      $(".scenes").append(el);
    }
    menu();
  }

  function menu() {
    $(".scenes").hidden = mode !== "sim" || !config.control;
    text($(".menu-note"), mode === "sim" ? "Semua angka di layar dibuat oleh laptop ini, bukan dari kamera." : config.control ? "" : "Dibuka dari perangkat lain: hanya bisa dilihat.");
  }

  function toast(message) {
    const el = $(".toast");
    text(el, message);
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 5000);
  }
}
