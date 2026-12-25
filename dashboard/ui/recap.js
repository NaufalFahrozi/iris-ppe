// Rekap K3: satu kalimat kesimpulan, satu grafik utama, lama pelanggaran di zona, lalu catatan kejadian.
import { kindRows, percentLine } from "./charts.js";
import { html, setMark, sync, text } from "./dom.js";

const REFRESH_MS = 5000, SHORT = 12;
const MARKUP = `
<section class="page recap">
  <div class="filters">
    <div class="pick span" role="group" aria-label="Rentang waktu"></div>
    <div class="pick where" role="group" aria-label="Lokasi"></div>
  </div>
  <div class="lead"><div><h1></h1><p class="lines"></p></div><button type="button" class="copy">Salin rangkuman</button></div>
  <div class="split">
    <figure class="main-chart"><figcaption></figcaption><div class="slot"></div><p class="hint">Dihitung per penolakan atau alarm menurut kamera, bukan per orang. Jenisnya diambil saat ditolak atau saat alarm berbunyi. Kosong berarti tidak ada catatan, belum tentu aman.</p></figure>
    <figure class="side-chart"><figcaption>Lama kejadian di zona</figcaption><div class="spans"></div><p class="hint"></p></figure>
  </div>
  <figure class="comply"><figcaption>Orang dengan helm dan rompi lengkap, per menit</figcaption></figure>
  <section class="log">
    <header><h2>Catatan kejadian</h2><p class="count"></p><a class="get" data-what="event" download>Unduh catatan (CSV)</a><a class="get" data-what="jam" download>Unduh rekap per jam (CSV)</a></header>
    <div class="scroll"><table><thead><tr><th>Waktu</th><th>Lokasi</th><th>Kejadian</th><th>APD kurang</th><th class="num">Orang di area</th></tr></thead><tbody></tbody></table></div>
    <button type="button" class="all"></button>
  </section>
</section>`;

export function createRecap(actions) {
  const root = html(MARKUP), $ = (sel) => root.querySelector(sel);
  const bars = kindRows(), line = percentLine();
  let span = "30", where = "semua", on = false, timer = 0, asked = 0, copied = "", all = false, rows = [], total = 0;
  $(".main-chart .slot").append(bars);
  $(".comply").append(line);

  const choices = (el, items, get, set) => {
    sync(el, items, () => html(`<button type="button"></button>`), (b, [value, label]) => {
      text(b, label);
      b.value = value;
      b.setAttribute("aria-pressed", value === get());
      b.onclick = () => {
        set(value);
        for (const other of el.children) other.setAttribute("aria-pressed", other.value === value);
        refresh();
      };
    });
  };
  choices($(".span"), Object.entries(actions.ranges).sort((a, b) => ORDER.indexOf(a[0]) - ORDER.indexOf(b[0])), () => span, (v) => { span = v; });
  choices($(".where"), [["semua", "Semua lokasi"], ...actions.nodes.map((n) => [n.id, n.title])], () => where, (v) => { where = v; });
  $(".where").hidden = actions.nodes.length < 2;

  $(".copy").addEventListener("click", async () => {
    const ok = await copy(copied);
    actions.toast(ok ? "Rangkuman tersalin." : "Browser menolak menyalin. Blok teksnya, lalu Ctrl+C.");
  });

  $(".all").addEventListener("click", () => { all = !all; log(); });

  return { root, active(v) { if (v !== on) { on = v; v ? refresh() : clearTimeout(timer); } }, refresh, stop: () => { on = false; clearTimeout(timer); } };

  async function refresh() {
    clearTimeout(timer);
    if (!on) return;
    const mine = ++asked, filter = new URLSearchParams({ span, where, mode: actions.mode() });
    for (const a of root.querySelectorAll(".get")) a.href = `/iris/csv/${a.dataset.what}?${filter}`;
    const data = await fetch(`/iris/recap?${filter}`).then((r) => r.json()).catch(() => null);
    if (mine !== asked || !on) return;  // saringannya sudah diganti lagi
    if (data) draw(data);
    timer = setTimeout(refresh, REFRESH_MS);
  }

  function draw(d) {
    text($(".lead h1"), d.title.replace(/(\d+) (?=hari|menit|pelanggaran)/g, "$1\u00a0"));  // angka tidak terpisah dari satuannya
    text($(".lines"), d.lines.join(" "));
    copied = [`Rekap IRIS, ${where === "semua" ? "semua lokasi" : actions.nodes.find((n) => n.id === where).title}`, `${d.title}.`, ...d.lines].join("\n");
    $(".copy").hidden = !d.count;
    const session = d.span === "sesi";
    text($(".main-chart figcaption"), session ? "Pelanggaran per menit, 30 menit terakhir" : "Pelanggaran menurut jam kejadian");
    bars.update(session
      ? { labels: d.session.labels, kinds: d.session.kinds, every: 5, describe: (l) => `Pukul ${l}` }
      : { labels: d.chart.labels, kinds: d.chart.kinds, every: 3, trim: true, describe: (l) => `Pukul ${l}.00 sampai ${l}.59` });
    $(".comply").hidden = !session;
    if (session) {
      const n = d.session.comply.length;
      line.update(d.session.comply.map((v, i) => (v === null ? null : [(100 * (i + 0.5)) / n, v])));
    }
    const side = $(".side-chart"), most = Math.max(1, ...d.durations.map((x) => x.n));
    side.classList.toggle("none", !d.durations.length);
    sync($(".spans"), d.durations, () => html(`<div><span></span><i></i><b></b></div>`), (el, x) => {
      text(el.querySelector("span"), `${x.label} detik`);
      text(el.querySelector("b"), x.n);
      el.querySelector("i").style.setProperty("--p", x.n / most);
    });
    const ended = d.durations.reduce((a, x) => a + x.n, 0), calm = ended - d.alarmed;
    text($(".side-chart .hint"), !ended ? "Belum ada kejadian zona yang selesai."
      : `${ended} kejadian selesai: ${d.alarmed} sampai alarm, ${calm} berhenti di peringatan. Selesai berarti sudah lengkap atau orangnya pergi. Tanpa helm dan rompi langsung alarm. Di bawah ${d.from} detik tidak dicatat.${d.cut ? ` ${d.cut} kejadian lain terputus gangguan.` : ""}`);
    $(".log").classList.toggle("none", !d.log.length);
    rows = d.log;
    total = d.count;
    log();
  }

  function log() {
    const shown = all ? rows.length : Math.min(rows.length, SHORT);
    text($(".count"), total > shown ? `${shown} terbaru dari ${total} catatan` : total ? `${total} catatan` : "Belum ada kejadian di rentang ini.");
    $(".all").hidden = rows.length <= SHORT;
    text($(".all"), all ? `Tampilkan ${SHORT} terbaru saja` : `Tampilkan ${rows.length} catatan`);
    sync($("tbody"), all ? rows : rows.slice(0, SHORT), () => html(`<table><tr><td></td><td></td><td><i class="m"></i><span></span></td><td></td><td class="num"></td></tr></table>`).querySelector("tr"), (tr, e) => {
      [e.time, e.node, null, e.what, e.count].forEach((v, i) => { if (i !== 2) text(tr.children[i], v); });
      setMark(tr.querySelector(".m"), e.tone);
      text(tr.querySelector("span"), e.label);
    });
  }
}

const ORDER = ["sesi", "hari", "kemarin", "7", "30", "semua"];

async function copy(value) {
  try { await navigator.clipboard.writeText(value); return true; } catch { return false; }  // bukan localhost/https
}
