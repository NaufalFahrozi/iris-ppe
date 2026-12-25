// Gambar pekerja tanpa wajah untuk layar yang tidak menerima gambar kamera (HP dan simulasi).
// APD yang tidak terdeteksi digambar garis putus-putus di tempat seharusnya.
import { html } from "./dom.js";

const VEST = "M120 160L96 169C84 175 80 186 80 200L75 384H225L220 200C220 186 216 175 204 169L180 160L150 236Z";
const BODY = `
  <path class="w-leg" d="M78 368H222L213 572H161L150 424L139 572H87Z"/>
  <path class="w-boot" d="M86 564h54v38H66q0-26 20-38zM214 564h-54v38h74q0-26-20-38z"/>
  <g class="w-sleeve"><path d="M82 200L56 290L60 366"/><path d="M218 200L244 290L240 366"/></g>
  <circle class="w-skin" cx="60" cy="392" r="17"/><circle class="w-skin" cx="240" cy="392" r="17"/>
  <path class="w-shirt" d="M130 156C100 164 72 170 65 200L62 384H238L235 200C228 170 200 164 170 156Z"/>
  <path class="w-neck" d="M132 122h36v40q-18 20-36 0z"/><ellipse class="w-skin" cx="150" cy="92" rx="39" ry="47"/>
  <path class="w-hair" d="M111 88q0-46 39-46t39 46q-6-22-20-24-19 8-38 0-14 2-20 24z"/>`;

export function worker() {
  return html(`<svg class="worker" viewBox="30 18 240 590" aria-hidden="true">${BODY}
    <g class="has-vest"><path class="w-vest" d="${VEST}"/>
      <path class="w-tape" d="M95 170h17v214H95zM188 170h17v214h-17zM78 268h144v24H78zM76 326h148v24H76z"/>
      <path class="w-seam" d="M150 236V384"/></g>
    <path class="no-vest" d="${VEST}"/>
    <g class="has-helmet"><path class="w-helmet" d="M99 82a51 54 0 0 1 102 0z"/><path class="w-ridge" d="M138 31h24v48h-24z"/>
      <rect class="w-helmet" x="88" y="78" width="124" height="16" rx="8"/></g>
    <path class="no-helmet" d="M99 60a51 46 0 0 1 102 0h5a7.500 7.500 0 0 1 0 15H94a7.500 7.500 0 0 1 0-15z"/>
  </svg>`);
}

export function dress(svg, person) {
  svg.classList.toggle("bare-head", !person.helmet);
  svg.classList.toggle("bare-chest", !person.vest);
}
