// Pembantu DOM kecil. Teks dari MQTT selalu lewat text(), tidak pernah lewat html(): brokernya bisa ditulisi orang lain.

export function html(markup) {
  const t = document.createElement("template");
  t.innerHTML = markup.trim();
  return t.content.firstElementChild;
}

export function text(el, value) {
  const v = String(value ?? "");
  if (el.textContent !== v) el.textContent = v;
}

// Samakan jumlah anak dengan jumlah data dan pakai ulang elemen yang ada, jadi tidak ada kedip
export function sync(parent, items, make, patch) {
  while (parent.children.length > items.length) parent.lastElementChild.remove();
  while (parent.children.length < items.length) parent.append(make());
  items.forEach((item, i) => patch(parent.children[i], item, i));
}

const PATHS = {
  ok: "M4 12.5l5.2 5.200L20 7",
  stop: "M6 6l12 12M18 6L6 18",
  warn: "M12 5v9M12 18.500v.2",
  fault: "M12 5v9M12 18.500v.2",
  idle: "M6 12h12",
  off: "M6 12h12",
  none: "M6 12h12",
  wait: "M12 3.500a8.500 8.500 0 1 0 .01 0M12 8v4.500l3 1.800",
};
// Tanda bentuk untuk tiap status, supaya status tidak pernah dibedakan warna saja
export const mark = (tone) =>
  `<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><path d="${PATHS[tone] ?? PATHS.off}"/></svg>`;

export function setMark(el, tone) {
  if (el.dataset.tone === tone) return;
  el.dataset.tone = tone;
  el.innerHTML = mark(tone);
}

export const comma = (x, digits = 1) => x.toFixed(digits).replace(".", ",");
