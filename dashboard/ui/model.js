// Halaman Model: seberapa sering model benar, salahnya di mana, dan apa yang ia pilih 30 menit terakhir.
import { CLASS, legend, percentLine } from "./charts.js";
import { comma, html, sync, text } from "./dom.js";

const REFRESH_MS = 5000;
const NAMES = { PATUH: "Patuh", TANPA_HELM: "Tanpa helm", TANPA_ROMPI: "Tanpa rompi", TANPA_APD: "Tanpa APD", KOSONG: "Kosong" };
const MARKUP = `
<section class="page model">
  <div class="lead"><div><h1></h1><p class="lines"></p></div><a class="report" href="/iris/model/laporan" target="_blank" rel="noopener">Buka laporan evaluasi</a></div>
  <div class="split">
    <figure class="matrix"><figcaption>Tebakan model dibanding kenyataan, jumlah baris uji</figcaption><table><thead></thead><tbody></tbody></table>
      <figcaption class="second">Akurasi menurut cahaya di gambar</figcaption><div class="spans light"></div></figure>
    <figure class="compare"><figcaption>Dibanding model lain, data uji yang sama</figcaption>
      <table><thead><tr><th></th><th class="num">Akurasi</th><th class="num">Presisi</th><th class="num">Recall</th><th class="num">F1</th></tr></thead><tbody></tbody></table></figure>
  </div>
  <section class="session"><h2>30 menit terakhir</h2><div class="lanes"></div><p class="ticks"></p></section>
</section>`;

export function createModel(actions) {
  const root = html(MARKUP), $ = (sel) => root.querySelector(sel);
  let on = false, timer = 0;
  $(".session h2").after(legend(Object.entries(NAMES).map(([k, v]) => [v, CLASS[k]])));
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
    sync($(".lanes"), d.session.nodes, lane, (el, n) => {
      text(el.querySelector("h3"), n.title);
      sync(el.querySelector(".runs"), n.runs, () => document.createElement("i"), (i, r) => {
        i.className = CLASS[r.key] ?? "cls-empty";
        Object.assign(i.style, { left: `${r.left}%`, width: `${r.width}%` });
        i.title = r.cls;
      });
      el.line.update(gaps(n.light));
    });
    sync($(".ticks"), d.session.ticks, () => document.createElement("span"), (el, t) => { text(el, t.label); el.style.left = `${t.at}%`; });
  }

  function lane() {
    const el = html(`<div class="lane"><h3></h3><p>Kelas pilihan model</p><div class="runs"></div><p>Cahaya di gambar</p></div>`);
    el.line = percentLine();
    el.append(el.line);
    return el;
  }

  function evaluation(d) {
    const head = $(".matrix thead");
    head.replaceChildren(html(`<table><tr><th>Kenyataan</th></tr></table>`).querySelector("tr"));
    for (const c of d.classes) head.firstElementChild.append(cell("th", c));
    head.firstElementChild.append(cell("th", "Dikenali"));
    sync($(".matrix tbody"), d.matrix, () => document.createElement("tr"), (tr, row, i) => {
      const sum = row.reduce((a, b) => a + b, 0) || 1;
      tr.replaceChildren(cell("th", d.classes[i]), ...row.map((v, j) => {
        const td = cell("td", v);
        td.className = i === j ? "right" : v ? "wrong" : "zero";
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

// Sisipkan celah di tempat data kamera terputus, supaya garisnya tidak menyambung melewati waktu yang kosong
function gaps(points) {
  const out = [];
  points.forEach((p, i) => { if (i && p[0] - points[i - 1][0] > 1.2) out.push(null); out.push(p); });
  return out;
}
