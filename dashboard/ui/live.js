// Layar gerbang dan zona: putusan, gambar kamera dengan palang sebagai bingkainya, kejadian terakhir, dan rincian.
// Semua kalimat dan keputusan tampilan datang dari view.py; di sini hanya menggambar.
import { html, mark, setMark, sync, text } from "./dom.js";
import { createPreview } from "./preview.js";
import { dress, worker } from "./worker.js";

const MARKUP = `
<section class="live">
  <section class="verdict" aria-live="polite">
    <h1 data-verdict></h1>
    <p class="why"></p>
    <p class="do"></p>
    <p class="timer"><b></b><span></span></p>
    <button type="button" class="hush"></button>
  </section>

  <section class="scene">
    <div class="view">
      <div class="sketch"><i class="floor"></i><div class="crowd"></div><p class="note"></p></div>
      <div class="shot"><canvas width="1280" height="720"></canvas><div class="boxes"></div></div>
      <div class="blind"><b>Tidak ada gambar</b></div>
      <p class="dim">${mark("warn")}<span>Gambar terlalu gelap, hasilnya kurang bisa dipercaya</span></p>
    </div>
    <div class="band">
      <p class="position"></p>
      <div class="rail"><i class="fill"></i><span class="t-warn"></span><span class="t-alarm"></span></div>
    </div>
    <div class="arm" aria-hidden="true"></div>
    <div class="hinge" aria-hidden="true"><i class="lamp"></i></div>
  </section>

  <section class="strip">
    <h2>Kejadian terakhir</h2>
    <ol class="events"></ol>
    <p class="quiet"></p>
    <button type="button" class="more" aria-expanded="false"><span></span></button>
  </section>

  <section class="details">
    <article class="d-camera">
      <h2>Kamera</h2>
      <dl><div><dt>Orang di area</dt><dd class="c-count"></dd></div><div><dt>Cahaya gambar</dt><dd class="c-light"></dd></div>
      <div><dt>Kecepatan</dt><dd class="c-fps"></dd></div></dl>
    </article>
    <article class="d-model">
      <h2>Model</h2>
      <p class="m-name"></p>
      <p class="m-class"><b></b><span></span></p>
      <div class="chances"></div>
      <table class="reasons"><caption></caption><tbody></tbody></table>
    </article>
    <article class="d-board">
      <h2></h2>
      <p class="b-got"></p>
      <p class="b-say">Layar OLED di kotaknya:</p>
      <div class="oled" role="img"><p></p><p></p><p></p><p></p></div>
      <dl><div><dt>Lampu</dt><dd class="b-led"></dd></div><div class="b-arm"><dt>Palang</dt><dd></dd></div><div><dt>Buzzer</dt><dd class="b-buzzer"></dd></div></dl>
      <p class="b-age"></p>
    </article>
  </section>
</section>`;

const LED = { green: "Hijau", yellow: "Kuning", red: "Merah" };
const SAVED = "iris-rincian";

export function createLive(actions) {
  const root = html(MARKUP);
  const $ = (sel) => root.querySelector(sel);
  let node = null, hushed = "", now = "";

  const preview = createPreview($(".shot canvas"), {
    onChange: (on) => root.classList.toggle("previewing", on),
    onFrame: (marks, w, h) => { $(".shot").style.aspectRatio = `${w} / ${h}`; boxes(marks); },
  });

  $(".hush").addEventListener("click", async () => {
    const at = now;
    if (await actions.reset(node)) { hushed = at; hush(); }
  });
  $(".more").addEventListener("click", () => open(!root.classList.contains("opened")));
  open(remember() === "1");

  const title = $("h1");
  new ResizeObserver(fit).observe($(".verdict"));
  document.fonts?.ready.then(fit);

  return {
    root,
    stop: () => preview.stop(),
    pause: () => preview.watch([], ""),
    update(d) {
      node = d.node;
      root.dataset.mode = d.mode;
      root.dataset.tone = d.board.tone;
      root.dataset.gate = d.gate.position === "open" ? "open" : d.gate.position ? "closed" : "unknown";
      if (title.textContent !== d.board.title) { title.textContent = d.board.title; fit(); }
      text($(".why"), d.board.reason.replace(/ gambar\b(?= tanpa)/, "\u00a0gambar"));  // "gambar tanpa helm" sebaris terbaca lain
      text($(".do"), d.board.detail);
      $(".hush").hidden = !d.board.can_reset || !actions.control;
      now = [d.node, d.board.title, ...Object.values(d.board.ppe)].join();
      hush();
      scene(d);
      strip(d);
      details(d);
      preview.watch(d.camera.ports, d.node);
    },
  };

  // Alat hanya mendiamkan pelanggaran yang ada saat ditekan. Begitu keadaannya berganti, tombolnya siap lagi
  function hush() {
    const done = hushed === now;
    if (!done) hushed = "";
    $(".hush").disabled = done;
    text($(".hush"), done ? "Bunyi diam sampai pelanggaran ini selesai" : `Diamkan bunyi ${root.dataset.mode === "zone" ? "zona" : "gerbang"}`);
  }

  // Pengaman saja: semua kata putusan muat di ukuran yang sama, kecuali hurufnya belum termuat
  function fit() {
    title.style.fontSize = "";
    const room = title.clientWidth, need = title.scrollWidth;
    if (room && need > room) title.style.fontSize = `${(parseFloat(getComputedStyle(title).fontSize) * room) / need}px`;
  }

  function open(on) {
    root.classList.toggle("opened", on);
    $(".more").setAttribute("aria-expanded", on);
    text($(".more span"), on ? "Tutup rincian" : "Rincian");
    try { localStorage.setItem(SAVED, on ? "1" : "0"); } catch { /* penyimpanan browser dimatikan */ }
  }

  function scene(d) {
    const live = d.camera.live;
    root.classList.toggle("blinded", !live);
    $(".dim").hidden = !d.dark || /gelap/i.test(d.board.title + d.board.reason);  // cukup disebut sekali
    root.classList.toggle("dark", d.dark);
    root.dataset.doubt = d.doubt ?? "";
    text($(".position"), { open: "Palang terbuka", closed: "Palang tertutup", unknown: "Tidak terpantau" }[root.dataset.gate]);
    const lamp = $(".lamp");
    lamp.dataset.led = d.device.known ? d.device.led ?? "off" : "unknown";
    lamp.classList.toggle("blink", !!d.device.blink);

    root.classList.toggle("empty", live && !d.people.length);
    const crowd = $(".crowd");
    crowd.dataset.count = d.people.length;
    sync(crowd, d.people.length || !live ? d.people : [null], person, (el, p) => {
      el.classList.toggle("ghost", !p);
      el.style.left = `${100 * (p ? p.x : 0.5)}%`;
      dress(el.querySelector(".worker"), p ?? { helmet: true, vest: true });
      if (p) tag(el.querySelector(".tag"), p.lack.length && d.board.tone !== "off" ? "stop" : d.board.tone === "off" || d.dark ? "off" : "ok", p.lack.length ? p.tag : p.tag.replace("Lengkap", d.doubt ?? "Lengkap"), d.mode === "zone" && d.people.filter((o) => o.lack.length).length > 1 ? p.seconds : 0);
    });
    $(".note").hidden = d.sim;  // label "Data simulasi" sudah ada di bilah atas
    text($(".note"), "Digambar dari data, gambar kamera hanya tampil di laptop");

    $(".timer").hidden = !d.timer;
    text($(".timer b"), d.timer?.value);
    text($(".timer span"), d.timer?.label);

    if (d.mode !== "zone") return;
    // Rel dari 0 sampai 4 detik setelah batas alarm; berhenti di ujung kalau pelanggarannya lebih lama
    const z = d.zone, end = z.alarm + 4, at = z.known ? Math.min(z.seconds / end, 1) : 0;
    root.dataset.phase = !z.known || !z.seconds ? "calm" : z.seconds >= z.alarm || d.board.tone === "stop" ? "alarm" : z.seconds >= z.warn ? "warn" : "early";
    $(".fill").style.transform = `scaleX(${at})`;
    $(".t-warn").style.left = `${(100 * z.warn) / end}%`;
    $(".t-alarm").style.left = `${(100 * (z.early ?? z.alarm)) / end}%`;
    $(".t-warn").hidden = z.early !== null && z.early - z.warn < 3;  // tulisannya akan bertumpuk
    root.classList.toggle("tight", z.early !== null);  // di HP jaraknya terlalu sempit untuk dua tulisan
    text($(".t-warn"), `Peringatan di detik ${z.warn}`);
    text($(".t-alarm"), `Alarm di detik ${z.early ?? z.alarm}`);
  }

  function person() {
    const el = html(`<div class="person"><p class="tag"><i class="m"></i><b></b><span></span></p></div>`);
    el.append(worker());
    return el;
  }

  function tag(el, tone, label, seconds) {
    el.dataset.tone = tone;
    setMark(el.querySelector(".m"), tone);
    el.querySelector(".m").hidden = tone === "off";  // garis datar di depan nama terbaca seperti tanda kurang
    const [, no, name] = label.match(/^(?:(\d+)\. )?(.*)$/), number = el.querySelector("b");
    if (number) text(number, no ?? "");
    text(el.querySelector("span"), `${number ? name : label}${seconds ? ` ${Math.floor(seconds)} detik` : ""}`);
  }

  // Kotak di atas gambar kamera. Datanya menempel di frame yang sama, jadi tidak pernah tertinggal dari orangnya
  function boxes(marks) {
    // Nomor dari kiri ke kanan, sama dengan yang disebut di papan putusan
    const inside = marks.filter((m) => m.in).sort((a, b) => a.box[0] + a.box[2] - b.box[0] - b.box[2]);
    const number = (m) => (inside.length > 3 ? `${inside.indexOf(m) + 1}. ` : "");
    sync($(".boxes"), marks, () => html(`<div class="box"><p class="tag"><i class="m"></i><span></span></p></div>`), (el, m) => {
      const [x1, y1, x2, y2] = m.box, lack = [!m.helmet && "helm", !m.vest && "rompi"].filter(Boolean);
      Object.assign(el.style, { left: `${100 * x1}%`, top: `${100 * y1}%`, width: `${100 * (x2 - x1)}%`, height: `${100 * (y2 - y1)}%` });
      const tone = !m.in ? "out" : m.wait ? "wait" : lack.length ? "stop" : "ok";
      el.dataset.tone = tone;
      tag(el.querySelector(".tag"), tone === "ok" && root.dataset.doubt ? "off" : tone, number(m) + ({ out: "", wait: "Diperiksa", ok: root.dataset.doubt || "Lengkap" }[tone] ?? `Tanpa ${lack.join(" dan ")}`),
          root.dataset.mode === "zone" && tone === "stop" && inside.filter((o) => !o.helmet || !o.vest).length > 1 ? m.s : 0);
    });
    untangle(marks);
  }

  // Tulisan per orang tidak boleh saling menutupi: coba di atas kotak, di dalam, lalu di bawah. Kalau semuanya
  // terpakai tinggal tandanya. Yang belum lengkap memilih tempat lebih dulu.
  function untangle(marks) {
    const area = $(".boxes"), W = area.clientWidth, H = area.clientHeight, taken = [];
    const tags = [...area.children].map((el, i) => ({ el, tag: el.querySelector(".tag"), box: marks[i].box }))
      .filter((t) => t.el.dataset.tone !== "out").sort((a, b) => (b.el.dataset.tone === "stop") - (a.el.dataset.tone === "stop"));
    for (const t of tags) t.tag.classList.remove("short");
    const sizes = tags.map(({ tag }) => [tag.offsetWidth, tag.offsetHeight]);
    tags.forEach(({ el, tag, box: [x1, y1, x2, y2] }, i) => {
      const place = (w, h) => {
        const x = Math.max(0, Math.min(W - w, W * x1));
        for (const y of [H * y1 - h, H * y1, H * y2, H * y2 - h]) {
          if (y >= 0 && y + h <= H && !taken.some((r) => x < r[2] && x + w > r[0] && y < r[3] && y + h > r[1])) return [x, y, x + w, y + h];
        }
        return null;
      };
      const [w, h] = sizes[i], full = place(w, h), at = full ?? place(h, h) ?? [W * x1, H * y1, W * x1 + h, H * y1 + h];
      tag.classList.toggle("short", !full);
      taken.push(at);
      tag.style.transform = `translate(${at[0] - W * x1 - el.clientLeft}px, ${at[1] - H * y1 - el.clientTop}px)`;
    });
  }

  function strip(d) {
    sync($(".events"), d.recent.slice(0, 4), () => html(`<li><i class="m"></i><b></b><span></span><time></time></li>`), (el, e) => {
      setMark(el.querySelector(".m"), e.tone);
      text(el.querySelector("b"), e.label);
      text(el.querySelector("span"), e.what);
      text(el.querySelector("time"), e.time);
    });
    const none = $(".quiet");
    none.hidden = d.recent.length > 0;
    text(none, `Belum ada sejak pukul ${d.since}`);
  }

  function details({ camera, explain, model, device, fps }) {
    if (!root.classList.contains("opened")) return;
    text($(".c-count"), camera.live ? camera.count : "belum ada data");
    text($(".c-light"), camera.light ?? "belum ada data");
    text($(".c-fps"), fps === null ? "belum ada data" : `${fps} gambar per detik`);

    text($(".m-name"), [model.name || "scikit-learn", model.score].filter(Boolean).join(", "));
    text($(".m-class b"), explain.who ? explain.for : model.cls ?? "Belum ada data");
    text($(".m-class span"), model.cls === null || model.empty ? "" : model.shift || (model.conf === null ? "" : `yakin ${model.conf}%`));
    sync($(".chances"), model.probs, () => html(`<div class="chance"><span></span><i></i><b></b></div>`), (el, p) => {
      el.classList.toggle("chosen", p.chosen);
      text(el.querySelector("span"), p.label);
      text(el.querySelector("b"), p.pct === null ? "" : `${p.pct}%`);
      el.querySelector("i").style.setProperty("--p", p.p ?? 0);
    });
    text($(".reasons caption"), explain.rows.length ? explain.who || camera.count === 1 ? "Yang paling menentukan:" : `${explain.for}. Yang paling menentukan:` : explain.note);
    sync($(".reasons tbody"), explain.rows.slice(0, 3), () => html(`<table><tr><td></td><td></td></tr></table>`).querySelector("tr"), (el, r) => {
      text(el.children[0], r.say);
      text(el.children[1], r.pro ? "menguatkan" : "melemahkan");
    });

    text($(".d-board h2"), root.dataset.mode === "zone" ? "Kotak zona" : "Kotak gerbang");
    $(".d-board").classList.toggle("dead", !device.known);
    // Kelas yang diterima sudah tertulis di OLED-nya, jadi baris ini hanya muncul kalau ada yang tidak biasa
    const odd = !device.known ? "Tidak ada kabar dari alat" : device.test ? "Mode uji, bukan kamera" : device.received ? "" : "Belum menerima kelas";
    $(".b-got").hidden = !odd;
    text($(".b-got"), odd);
    text($(".b-led"), device.known ? `${LED[device.led] ?? "Mati"}${device.blink ? ", berkedip" : ""}` : "tidak diketahui");
    $(".b-arm").hidden = device.known && !device.servo;
    text($(".b-arm dd"), device.servo ?? "tidak diketahui");
    text($(".b-buzzer"), device.buzzer ?? "tidak diketahui");
    root.querySelectorAll(".oled p").forEach((p, i) => text(p, device.oled?.[i] || " "));
    $(".oled").setAttribute("aria-label", `Isi layar OLED: ${(device.oled ?? []).filter(Boolean).join(", ")}`);
    $(".b-age").hidden = device.known;
    text($(".b-age"), device.age ?? "");
  }
}

function remember() {
  try { return localStorage.getItem(SAVED); } catch { return null; }
}
