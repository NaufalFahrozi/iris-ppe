// Pembantu DOM, bentuk papan bayangan APD (sesuai d/iris.js), dan lembar dialog (<dialog>).
// Semua teks dari MQTT atau server selalu masuk lewat text(), tidak pernah lewat innerHTML.

export const APD_NAME = { helmet: "helm", vest: "rompi" };

export function html(markup) {
  const t = document.createElement("template");
  t.innerHTML = markup.trim();
  return t.content.firstElementChild;
}

export function text(el, value) {
  const v = String(value ?? "");
  if (el && el.textContent !== v) el.textContent = v;
}

export function sync(parent, items, make, patch) {
  while (parent.children.length > items.length) parent.lastElementChild.remove();
  while (parent.children.length < items.length) parent.append(make());
  items.forEach((item, i) => patch(parent.children[i], item, i));
}

// Lama kejadian: detik saja di bawah satu menit, supaya petugas tidak menghitung sendiri "228 detik".
export function duration(seconds, short = false) {
  const s = Math.floor(seconds);
  if (s < 60) return `${s} detik`;
  const rest = s % 60;
  return `${Math.floor(s / 60)} menit${rest && !short ? ` ${rest} detik` : ""}`;
}

export const comma = (x, digits = 1) => x.toFixed(digits).replace(".", ",");

const SHAPES = {
  helmet: {
    vb: "0 0 240 152",
    sil: '<path d="M28 112C24 62 54 28 94 19c1-7 5-11 12-12 13-2 27-2 40 1 7 1 10 5 11 12 32 12 50 44 51 82l24 13c10 6 7 20-5 20H30c-16 0-19-20-2-23z"/>',
    sisi: '<path d="M28 112C24 62 54 28 94 19 72 36 60 66 60 104z"/><path d="M28 112c56-12 124-15 180-10l24 13c10 6 7 20-5 20H30c-16 0-19-20-2-23z"/>',
    garis: '<path d="M94 98c-1-34 2-56 9-78M150 97c2-30 1-54-5-76"/>',
  },
  vest: {
    vb: "0 0 200 228",
    sil: '<path d="M56 12l22-4c5 30 13 52 22 68 9-16 17-38 22-68l22 4c8 2 12 9 13 20 2 30 8 46 23 60v112c0 6-3 9-9 9H29c-6 0-9-3-9-9V92c15-14 21-30 23-60 1-11 5-18 13-20z"/>',
    sisi: '<path d="M20 128h160v20H20zM20 170h160v20H20zM56 12l15-3v119H56zM129 9l15 3v116h-15z"/>',
    garis: '<path d="M100 76v136"/>',
  },
};

let seq = 0;

// ada = tergantung putih, hilang = cekungan gelap di papan, belum = garis putus,
// kembali = ada tapi barusan kurang: bendanya jatuh ke cekungannya sendiri.
export function apdNode(kind, state = "ada") {
  const b = SHAPES[kind] ?? SHAPES.helmet;
  const open = `<svg class="apd ${kind} ${state}" viewBox="${b.vb}" aria-hidden="true">`;
  if (state === "hilang") {
    const id = `iris-s-${++seq}`;
    return html(`${open}<defs><clipPath id="${id}">${b.sil}</clipPath></defs><g fill="var(--bibir)">${b.sil}</g><g clip-path="url(#${id})"><g fill="var(--lubang)" transform="translate(3 7)">${b.sil}</g></g><g class="tepi" fill="none" stroke="currentColor" stroke-width="4">${b.sil}</g></svg>`);
  }
  if (state === "belum") {
    return html(`${open}<g fill="none" stroke="currentColor" stroke-width="3" stroke-dasharray="8 8" stroke-linecap="round" opacity=".7">${b.sil}</g></svg>`);
  }
  const bekas = state === "kembali" ? `<g fill="var(--lubang)">${b.sil}</g>` : "";
  return html(`${open}${bekas}<g class="benda"><g fill="var(--bayang)" transform="translate(4 7)">${b.sil}</g><g fill="#fff">${b.sil}</g><g fill="var(--teduh)">${b.sisi}</g><g fill="none" stroke="var(--teduh)" stroke-width="4" stroke-linecap="round">${b.garis}</g><g class="luar" fill="none">${b.sil}</g></g></svg>`);
}

export function helmetSilhouettePath() {
  return SHAPES.helmet.sil;
}

export function vestSilhouettePath() {
  return SHAPES.vest.sil;
}

// Lembar samping (<dialog>) yang aman: judul selalu lewat text(), isi dan kaki berupa node DOM.
export function openDrawer(host, { title, body, footer = null }) {
  let d = host.querySelector("dialog.lembar");
  if (!d) {
    d = html(`<dialog class="lembar"><div class="lkepala"><h2></h2><button type="button" class="taut" data-tutup>Tutup</button></div><div class="lisi" tabindex="0"></div><div class="lkaki" hidden></div></dialog>`);
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    d.querySelector("[data-tutup]").addEventListener("click", () => d.close());
    host.append(d);
  }
  d.setAttribute("aria-label", title);
  text(d.querySelector(".lkepala h2"), title);
  const lisi = d.querySelector(".lisi");
  lisi.replaceChildren(...(Array.isArray(body) ? body : [body]));
  const lkaki = d.querySelector(".lkaki");
  if (footer) {
    lkaki.replaceChildren(...(Array.isArray(footer) ? footer : [footer]));
    lkaki.hidden = false;
  } else {
    lkaki.replaceChildren();
    lkaki.hidden = true;
  }
  if (!d.open) d.showModal();
  return d;
}
