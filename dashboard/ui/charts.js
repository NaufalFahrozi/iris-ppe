// Grafik HTML/SVG kecil. Tiap nilai bisa dibaca lewat penunjuk atau Tab, dan warnanya selalu punya nama di legenda.
import { html, sync, text } from "./dom.js";

export const KIND = { "Helm": "kind-helmet", "Rompi": "kind-vest", "Helm dan rompi": "kind-both" };
export const CLASS = { PATUH: "cls-ok", TANPA_HELM: "cls-helmet", TANPA_ROMPI: "cls-vest", TANPA_APD: "cls-none", KOSONG: "cls-empty" };

// Batas atas sumbu yang bulat: 1, 2, 5, 10, 20, ...
export function ceiling(max) {
  if (max <= 4) return 4;
  const base = 10 ** Math.floor(Math.log10(max));
  return [1, 2, 4, 5, 6, 8, 10].map((k) => k * base).find((v) => v >= max);
}

export function legend(items) {
  const el = html(`<p class="legend"></p>`);
  sync(el, items, () => html(`<span><i></i><em></em></span>`), (s, [name, cls]) => {
    s.querySelector("i").className = cls;
    text(s.querySelector("em"), name);
  });
  return el;
}

// Batang bertumpuk. kinds: { nama: [angka per kolom] }; every: tiap berapa kolom labelnya ditulis
export function stackedBars() {
  const root = html(`<div class="bars"><div class="grid"></div><div class="columns"></div><p class="tip" hidden></p></div>`);
  const grid = root.querySelector(".grid"), columns = root.querySelector(".columns"), tip = root.querySelector(".tip");
  root.update = ({ labels, kinds, every = 1, describe }) => {
    const names = Object.keys(kinds), totals = labels.map((_, i) => names.reduce((s, k) => s + kinds[k][i], 0));
    const top = ceiling(Math.max(...totals));
    sync(grid, [top, top / 2, 0], () => html(`<p><span></span></p>`), (el, v) => text(el.firstElementChild, v));
    sync(columns, labels, () => html(`<div class="column" tabindex="0"><div class="stack"></div><span></span></div>`), (el, label, i) => {
      sync(el.querySelector(".stack"), names.filter((k) => kinds[k][i]), () => document.createElement("i"), (bar, k) => {
        bar.className = KIND[k];
        bar.style.height = `${(100 * kinds[k][i]) / top}%`;
      });
      text(el.querySelector("span"), i % every ? "" : label);
      const parts = names.filter((k) => kinds[k][i]).map((k) => `tanpa ${k.toLowerCase()} ${kinds[k][i]}`);
      const say = `${describe(label)}: ${parts.length ? parts.join(", ") : "tidak ada pelanggaran"}`;
      el.setAttribute("aria-label", say);
      el.onpointerenter = el.onfocus = () => {
        text(tip, say);
        tip.hidden = false;
        const max = root.clientWidth - tip.offsetWidth;
        tip.style.left = `${Math.max(0, Math.min(max, el.offsetLeft + columns.offsetLeft + el.offsetWidth / 2 - tip.offsetWidth / 2))}px`;
      };
      el.onpointerleave = el.onblur = () => { tip.hidden = true; };
    });
  };
  return root;
}

// Garis 0-100%. points: [[x%, nilai]] atau null untuk celah
export function percentLine() {
  const root = html(`<div class="line"><div class="grid"><p><span>100%</span></p><p><span>50%</span></p><p><span>0%</span></p></div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path/></svg><p class="end"></p></div>`);
  root.update = (points) => {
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
