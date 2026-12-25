// Grafik HTML/SVG kecil. Tiap nilai bisa dibaca lewat penunjuk atau Tab, dan warnanya selalu punya nama di legenda.
import { html, sync, text } from "./dom.js";
import { dress, worker } from "./worker.js";

const LACKS = { "Helm": { helmet: false, vest: true }, "Rompi": { helmet: true, vest: false }, "Helm dan rompi": { helmet: false, vest: false } };

// Batas atas sumbu yang bulat: 1, 2, 5, 10, 20, ...
export function ceiling(max) {
  if (max <= 4) return 4;
  const base = 10 ** Math.floor(Math.log10(max));
  return [1, 2, 4, 5, 6, 8, 10].map((k) => k * base).find((v) => v >= max);
}

// Satu baris batang per jenis pelanggaran, dengan sumbu waktu dan skala yang sama. Jenisnya dibedakan gambar dan nama,
// bukan warna: hijau, kuning, dan merah di layar ini hanya untuk status.
// kinds: { nama: [angka per kolom] }; every: tiap berapa kolom labelnya ditulis; trim: buang ujung yang kosong
export function kindRows() {
  const root = html(`<div class="kinds"><div class="k-grid"></div><div class="k-rows"></div><div class="k-axis"></div><div class="k-touch"></div><p class="tip" hidden></p></div>`);
  const rows = root.querySelector(".k-rows"), axis = root.querySelector(".k-axis"), touch = root.querySelector(".k-touch"), tip = root.querySelector(".tip");
  root.update = ({ labels, kinds, every = 1, trim = false, describe }) => {
    const names = Object.keys(kinds), busy = labels.map((_, i) => names.some((k) => kinds[k][i]));
    let from = 0, to = labels.length;
    if (trim && busy.includes(true)) {
      from = Math.max(0, busy.indexOf(true) - 1);
      to = Math.min(labels.length, Math.max(busy.lastIndexOf(true) + 2, from + 8));
    }
    const cut = (list) => list.slice(from, to), shown = cut(labels), step = shown.length <= 18 ? 1 : every;
    const top = Math.max(1, ...names.flatMap((k) => kinds[k]));
    sync(rows, names, () => { const el = html(`<div class="kind"><p><b></b><span></span></p><div class="k-bars"></div></div>`); el.prepend(worker()); return el; }, (el, k) => {
      const values = cut(kinds[k]), most = Math.max(...values);
      dress(el.querySelector(".worker"), LACKS[k] ?? { helmet: true, vest: true });
      text(el.querySelector("b"), kinds[k].reduce((a, b) => a + b, 0));
      text(el.querySelector("span"), `Tanpa ${k.toLowerCase()}`);
      sync(el.querySelector(".k-bars"), values, () => html(`<div><i></i><em></em></div>`), (bar, v) => {
        bar.style.setProperty("--p", v / top);
        text(bar.querySelector("em"), v && v === most ? v : "");
      });
    });
    sync(root.querySelector(".k-grid"), shown, () => document.createElement("i"), (el, _, i) => el.classList.toggle("tick", !((from + i) % step)));
    sync(axis, shown, () => document.createElement("span"), (el, l, i) => text(el, (from + i) % step ? "" : l));
    sync(touch, shown, () => html(`<div tabindex="0"></div>`), (el, label, i) => {
      const parts = names.filter((k) => kinds[k][from + i]).map((k) => `tanpa ${k.toLowerCase()} ${kinds[k][from + i]}`);
      const say = `${describe(label)}: ${parts.length ? parts.join(", ") : "tidak ada pelanggaran"}`;
      el.setAttribute("aria-label", say);
      el.onpointerenter = el.onfocus = () => {
        text(tip, say);
        tip.hidden = false;
        const max = root.clientWidth - tip.offsetWidth;
        tip.style.left = `${Math.max(0, Math.min(max, el.offsetLeft + touch.offsetLeft + el.offsetWidth / 2 - tip.offsetWidth / 2))}px`;
      };
      el.onpointerleave = el.onblur = () => { tip.hidden = true; };
    });
  };
  return root;
}

// Garis 0-100%. points: [[x%, nilai]] atau null untuk celah; limit: nilai garis batas putus-putus
export function percentLine() {
  const root = html(`<div class="line"><div class="grid"><p><span>100%</span></p><p><span>50%</span></p><p><span>0%</span></p></div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path/></svg><p class="limit" hidden></p><p class="end"></p></div>`);
  root.update = (points, limit) => {
    root.querySelector(".limit").hidden = !limit;
    if (limit) root.querySelector(".limit").style.top = `${100 - limit}%`;
    let d = "", pen = false;
    for (const p of points) {
      if (!p) { pen = false; continue; }
      d += `${pen ? "L" : "M"}${p[0]} ${100 - p[1]}`;
      if (!pen) d += "h.01";  // satu titik tanpa tetangga tetap terlihat
      pen = true;
    }
    root.querySelector("path").setAttribute("d", d);
    const last = points.filter(Boolean).at(-1), end = root.querySelector(".end");
    end.hidden = !last;
    if (!last) return;
    text(end, `${Math.round(last[1])}%`);
    end.style.top = `${100 - last[1]}%`;
  };
  return root;
}
