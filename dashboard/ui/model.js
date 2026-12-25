// Halaman Model: seberapa sering model benar, salahnya di mana, dan apa yang ia pilih 30 menit terakhir.
import { percentLine } from "./charts.js";
import { comma, html, sync, text } from "./dom.js";

const REFRESH_MS = 5000;
const LANES = [["PATUH", "Patuh"], ["TANPA_HELM", "Tanpa helm"], ["TANPA_ROMPI", "Tanpa rompi"], ["TANPA_APD", "Tanpa helm dan rompi"]];
const MARKUP = `
<section class="page model">
  <div class="lead"><div><h1></h1><p class="lines"></p></div><a class="report" href="/iris/model/laporan" target="_blank" rel="noopener">Buka laporan evaluasi</a></div>
  <div class="split">
    <figure class="matrix"><figcaption>Tebakan model dibanding kenyataan, jumlah baris uji</figcaption><table><thead></thead><tbody></tbody></table>
      <p class="hint"><i class="risk"></i>APD kurang tapi dianggap patuh. Ini yang bisa membuka palang.</p><p class="hint basis"></p></figure>
    <figure class="compare"><figcaption>Dibanding cara lain, data uji yang sama</figcaption>
      <table><thead><tr><th></th><th class="num">Akurasi</th><th class="num">Presisi</th><th class="num">Recall</th><th class="num">F1</th></tr></thead><tbody></tbody></table>
      <p class="hint">Presisi, recall, dan F1 adalah rata-rata empat kelas.</p>
      <figcaption class="second">Akurasi menurut cahaya di gambar</figcaption><div class="spans light"></div>
      <p class="hint">Data uji dibagi tiga sama banyak, dari gambar paling gelap ke paling terang.</p></figure>
  </div>
  <section class="session"><header><h2>30 menit terakhir</h2><span class="simulated">Data simulasi</span></header>
    <p class="hint">Kelas yang dipilih model. Kosong berarti tidak ada orang, arsiran berarti tidak ada data kamera.</p><div class="lanes"></div><p class="ticks"></p></section>
</section>`;

export function createModel(actions) {
  const root = html(MARKUP), $ = (sel) => root.querySelector(sel);
  let on = false, timer = 0;
  return { root, active(v) { if (v !== on) { on = v; v ? refresh() : clearTimeout(timer); } }, refresh, stop: () => { on = false; clearTimeout(timer); } };

  async function refresh() {
    clearTimeout(timer);
    if (!on) return;
    const mode = actions.mode(), data = await fetch(`/iris/model?mode=${mode}`).then((r) => r.json()).catch(() => null);
    if (!on || mode !== actions.mode()) return;
    if (data) draw(data);
    timer = setTimeout(refresh, REFRESH_MS);
  }

  function draw(d) {
    root.classList.toggle("unready", !d.ready);
    text($(".lead h1"), d.ready ? d.title : "Belum ada hasil evaluasi");
    text($(".lines"), d.ready ? d.lines.join(" ") : "Jalankan training/train_classifier.py, hasilnya muncul di sini.");
    if (d.ready) evaluation(d);
    $(".session .simulated").hidden = actions.mode() !== "sim";
    sync($(".lanes"), d.session.nodes, lane, (el, n) => {
      text(el.querySelector("h3"), n.title);
      const holes = silent(n.runs);
      sync(el.querySelector(".classes"), LANES, () => html(`<div><p></p><div class="runs"></div></div>`), (row, [key, label]) => {
        text(row.querySelector("p"), label);
        sync(row.querySelector(".runs"), [...holes, ...n.runs.filter((r) => r.key === key)], () => document.createElement("i"), (i, r) => {
          i.className = !r.key ? "silent" : r.key === "PATUH" ? "fine" : "";
          Object.assign(i.style, { left: `${r.left}%`, width: `${r.width}%` });
        });
      });
      el.line.update(gaps(n.light), d.session.dark);
    });
    sync($(".ticks"), d.session.ticks, () => document.createElement("span"), (el, t) => { text(el, t.label); el.style.left = `${t.at}%`; el.classList.toggle("first", t.at < 4); });
  }

  function lane() {
    const el = html(`<div class="lane"><h3></h3><div class="classes"></div><p>Cahaya di gambar <span>Garis putus: batas gelap</span></p></div>`);
    el.line = percentLine();
    el.append(el.line);
    return el;
  }

  function evaluation(d) {
    text($(".basis"), d.basis);
    const head = $(".matrix thead");
    head.replaceChildren(...html(`<table><tr><th></th><th colspan="${d.classes.length}">Tebakan model</th><th></th></tr><tr><th>Kenyataan</th></tr></table>`).querySelectorAll("tr"));
    for (const c of [...d.classes, "Tepat"]) head.lastElementChild.append(cell("th", c));
    sync($(".matrix tbody"), d.matrix, () => document.createElement("tr"), (tr, row, i) => {
      const sum = row.reduce((a, b) => a + b, 0) || 1;
      tr.replaceChildren(cell("th", d.classes[i]), ...row.map((v, j) => {
        const td = cell("td", v);
        td.className = i === j ? "right" : !v ? "zero" : j === d.ok_at ? "wrong risk" : "wrong";
        td.style.setProperty("--p", (v / sum).toFixed(3));
        return td;
      }), cell("td", `${Math.round(100 * d.recall[i])}%`));
      tr.lastElementChild.className = "sum";
    });
    sync($(".compare tbody"), d.compare, () => document.createElement("tr"), (tr, m) => {
      tr.className = m.used ? "used" : "";
      tr.replaceChildren(cell("th", m.used ? `${m.name}, dipakai` : m.name), ...m.values.map((v) => cell("td", typeof v === "number" ? comma(v, 3) : "–", "num")));
    });
    sync($(".light"), d.light, () => html(`<div><span></span><i></i><b></b></div>`), (el, g) => {
      text(el.querySelector("span"), `${g.name}, ${Math.round(100 * g.lo)}–${Math.round(100 * g.hi)}%`);
      text(el.querySelector("b"), `${Math.round(100 * g.acc)}%`);
      el.querySelector("i").style.setProperty("--p", g.acc);
    });
  }
}

function cell(name, value, cls = "") {
  const el = document.createElement(name);
  el.className = cls;
  text(el, value);
  return el;
}

// Bagian yang tidak punya prediksi sama sekali: kameranya mati, bukan "tidak ada orang"
function silent(runs) {
  const out = [];
  let end = 0;
  for (const r of runs) {
    if (r.left - end > 0.6) out.push({ left: end, width: r.left - end });
    end = Math.max(end, r.left + r.width);
  }
  if (100 - end > 0.6) out.push({ left: end, width: 100 - end });
  return out;
}

// Sisipkan celah di tempat data kamera terputus, supaya garisnya tidak menyambung melewati waktu yang kosong
function gaps(points) {
  const out = [];
  points.forEach((p, i) => { if (i && p[0] - points[i - 1][0] > 1.2) out.push(null); out.push(p); });
  return out;
}
