// Layar Gerbang dan Zona (mengikuti d/pantau.js, d/gerbang.html, d/zona.html):
// gambar kamera / foto contoh, papan putusan dengan papan bayangan APD, palang / garis waktu tunggal, dan drawer Rincian.
// Semua kalimat putusan, siapa kurang apa, dan tindakan datang dari view.py; di sini tidak ada aturan keputusan.
import { duration, APD_NAME, apdNode, html, openDrawer, sync, text } from "./dom.js";
import { createPreview } from "./preview.js";
import { NO_PEOPLE_LABEL, pickSample, SAMPLE_LABEL } from "./samples.js";

const LED_NAME = { green: "Hijau", yellow: "Kuning", red: "Merah" };
const TONE_NADA = { ok: "hijau", stop: "merah", warn: "kuning", idle: "netral", fault: "gangguan", off: "gangguan", none: "gangguan" };

const MOVE_MS = 40000;  // putus dari titik lama, sambung ulang TLS, lalu status pertama; biasanya jauh lebih cepat

const MARKUP = `
<div class="live-wrap">
  <main class="pantau">
    <div class="gambar">
      <div class="shot"><canvas width="1280" height="720"></canvas><div class="boxes"></div></div>
      <div class="contoh-wrap" hidden><img class="contoh-img" alt=""><div class="contoh-boxes"></div></div>
      <p class="dim" hidden>Gambar gelap, hasil kurang pasti</p>
      <span class="label" hidden></span>
      <div class="mati" hidden><div><span></span><div class="mati-aksi" hidden><button type="button" class="tombol" data-nyala></button><button type="button" class="taut" data-pilih>Pilih kamera lain</button></div></div></div>
      <button type="button" class="kam" data-ganti hidden><span></span> <u>Ganti</u></button>
    </div>
    <section class="panel" aria-live="polite">
      <h1><span class="judul-teks"></span> <span class="judul-detik" hidden></span></h1>
      <p class="alasan"></p>
      <div class="rak-orang"></div>
      <p class="aksi"></p>
      <div class="tmbl">
        <button type="button" class="tombol" data-diam hidden></button>
        <button type="button" class="tombol" data-pindah hidden></button>
        <button type="button" class="taut" data-rinci>Rincian</button>
      </div>
      <p class="hanyahp"></p>
    </section>
  </main>
  <footer class="lajur"><div class="isilajur"></div></footer>
</div>`;

export function createLive(actions) {
  const root = html(MARKUP);
  const $ = (sel) => root.querySelector(sel);
  let lastData = null;
  let lastRx = 0;
  let node = null;
  let hushed = "";
  let nowKey = "";
  let previewOn = false;
  let prevMissing = new Set();
  let lastPeopleSig = "";
  let paused = false;
  let detailsOpen = false;
  let lastDetailsDraw = 0;
  let moving = null;  // { node, until }: perintah pindah sudah dikirim, alatnya belum melapor dari titik ini

  const preview = createPreview($(".shot canvas"), {
    onChange(on) {
      previewOn = on;
      root.classList.toggle("previewing", on);
      if (lastData) renderCamera(lastData);
    },
    onFrame(marks, w, h) {
      $(".shot").style.setProperty("--rasio", String(w / h));
      renderLiveBoxes(marks);
    },
  });

  // Detik zona berjalan mulus antar pesan SSE: memperbarui judul putusan dan ruas garis waktu sekaligus.
  const zoneTicker = setInterval(() => {
    if (paused || !lastData || lastData.mode !== "zone") return;
    if (!lastData.zone.known || lastData.zone.seconds <= 0 || !lastData.camera.live) return;
    if (lastData.board.tone === "fault" || lastData.board.tone === "off") return;
    const sec = lastData.zone.seconds + (Date.now() - lastRx) / 1000;
    renderHeading(lastData, sec);
    renderZoneTimeline(lastData, sec);
  }, 250);

  $("[data-diam]").addEventListener("click", async () => {
    const at = nowKey;
    if (await actions.reset(node)) {
      hushed = at;
      syncHush();
    }
  });

  $("[data-nyala]").addEventListener("click", (e) => {
    const { camera } = e.currentTarget.dataset;
    if (camera) actions.chooseCamera(node, camera);
    else actions.openCameras(node);
  });
  for (const sel of ["[data-pilih]", "[data-ganti]"]) $(sel).addEventListener("click", () => actions.openCameras(node));

  $("[data-pindah]").addEventListener("click", async () => {
    const mine = moving = { node, until: Date.now() + MOVE_MS };
    syncMove();
    if (!(await actions.move(mine.node)) && moving === mine) moving = null;
    syncMove();
  });

  $("[data-rinci]").addEventListener("click", () => {
    if (lastData) showDetails(lastData);
  });

  return {
    root,
    stop() {
      detailsOpen = false;
      clearInterval(zoneTicker);
      preview.stop();
    },
    pause() {
      paused = true;
      detailsOpen = false;
      preview.watch([], "");
    },
    update(d) {
      if (node !== d.node) {
        prevMissing = new Set();
        lastPeopleSig = "";
      }
      paused = false;
      lastData = d;
      lastRx = Date.now();
      node = d.node;
      root.dataset.mode = d.mode;
      root.dataset.nada = TONE_NADA[d.board.tone] ?? "gangguan";
      // Palang mengikuti posisi yang dilaporkan alat, bukan putusan.
      root.dataset.palang = d.gate.position === "open" ? "terbuka" : d.gate.position ? "tertutup" : "unknown";
      root.classList.toggle("gelap", !!d.dark);

      renderHeading(d, d.zone.seconds);
      // Dua orang atau lebih: daftar per orang di bawahnya sudah menyebut hal yang sama.
      $(".alasan").hidden = !d.dark && !isDisrupted(d) && d.people?.length > 1 && d.people.some((p) => p.lack.length);
      text($(".alasan"), d.board.reason);
      text($(".aksi"), d.board.detail);
      $(".aksi").hidden = !d.board.detail;

      const btn = $("[data-diam]");
      btn.hidden = !d.board.can_reset || !actions.control;
      nowKey = [d.node, d.board.title, ...Object.values(d.board.ppe)].join("|");
      syncHush();
      syncMove();

      renderPeople(d);
      renderCamera(d);
      renderFooter(d);
      text($(".hanyahp"), `${d.health.text}. Gambar kamera hanya ada di laptop.`);

      preview.watch(actions.control && !d.sim ? d.camera.ports : [], d.node);
      if (detailsOpen && Date.now() - lastDetailsDraw >= 500) showDetails(d, { refresh: true });
    },
  };

  function lackText(lack) {
    return `tanpa ${lack.map((k) => APD_NAME[k]).join(" dan ")}`;
  }

  function isDisrupted(d) {
    return !d.camera.live || ["fault", "off", "none"].includes(d.board.tone);
  }

  function renderHeading(d, seconds) {
    text($(".judul-teks"), d.board.title);
    const durEl = $(".judul-detik");
    const showDur = d.mode === "zone" && d.zone.known && seconds > 0 && ["warn", "stop"].includes(d.board.tone);
    durEl.hidden = !showDur;
    if (showDur) text(durEl, duration(Math.max(1, seconds), true));  // "6 menit 23 detik" tidak muat sebesar judul
  }

  function syncHush() {
    const done = hushed === nowKey;
    if (!done) hushed = "";
    const btn = $("[data-diam]");
    btn.disabled = done;
    text(btn, done ? "Bunyi diam sampai pelanggaran ini selesai" : "Diamkan bunyi");
  }

  function syncMove() {
    const d = lastData;
    if (!d) return;
    if (moving?.node === d.node && !d.can_move && d.device.known) moving = null;  // sudah melapor dari sini
    if (moving && Date.now() > moving.until) {
      if (moving.node === d.node) actions.toast("Alatnya belum pindah. Cek apakah alatnya masih menyala.");
      moving = null;
    }
    const busy = moving?.node === d.node;
    const btn = $("[data-pindah]");
    btn.hidden = !actions.control || !(d.can_move || busy);
    btn.disabled = busy;
    text(btn, busy ? "Memindahkan alat" : "Pindahkan alat ke sini");
  }

  function renderCamera(d) {
    const mati = $(".mati");
    const contohWrap = $(".contoh-wrap");
    const label = $(".gambar .label");
    const dim = $(".dim");
    const disruption = isDisrupted(d);
    const input = d.inputs?.find((i) => i.node === d.node);
    const shown = previewOn && !d.sim && input?.state !== "menyiapkan";  // sedang berganti: gambar kamera lama jangan memakai nama yang baru

    $(".kam").hidden = !shown || !input?.camera || input.state === "gagal" || actions.rekam;  // gagal: gambarnya dari vision lain
    text($(".kam span"), input?.camera);
    $(".mati-aksi").hidden = true;

    dim.hidden = !d.dark || disruption || /gelap/i.test(`${d.board.title} ${d.board.reason}`);

    if (!actions.control) {
      contohWrap.hidden = true;
      label.hidden = true;
      mati.hidden = false;
      text(mati.querySelector("span"), "Gambar kamera hanya ada di laptop");
      return;
    }

    // Gambar yang sampai ke sini selalu baru (paling tua 2 detik), jadi tetap tampil walau alatnya terputus.
    if (shown) {
      contohWrap.hidden = true;
      label.hidden = true;
      mati.hidden = true;
      return;
    }

    if (disruption || input?.state === "menyiapkan") {
      contohWrap.hidden = true;
      label.hidden = true;
      mati.hidden = false;
      offerCamera(d, input);
      return;
    }

    if (d.sim) {
      const sample = pickSample(d.people);
      const img = $(".contoh-img");
      if (img.getAttribute("src") !== sample.src) img.src = sample.src;
      img.alt = `Contoh gambar kamera ${d.mode === "zone" ? "zona" : "gerbang"}`;
      contohWrap.hidden = false;
      mati.hidden = true;
      label.hidden = false;
      text(label, sample.matched ? SAMPLE_LABEL : NO_PEOPLE_LABEL);

      const boxItems = sample.matched && sample.boxes.length === d.people.length
        ? d.people.map((p, i) => ({ person: p, box: sample.boxes[i] }))
        : [];
      renderBoxes($(".contoh-boxes"), boxItems, d.doubt);
      return;
    }

    contohWrap.hidden = true;
    label.hidden = true;
    mati.hidden = false;
    text(mati.querySelector("span"), "Gambar kamera belum dikirim");
  }

  // Kotak gambar yang kosong menyebut sebabnya dan tombol untuk membetulkannya.
  function offerCamera(d, input) {
    const say = $(".mati span");
    if (d.moved) return text(say, "Tidak ada gambar");  // kameranya ikut pindah bersama alatnya
    if (!input || (input.state === "mati" && d.camera.live)) return text(say, "Tidak ada gambar");
    const place = d.mode === "zone" ? "zona" : "gerbang";
    text(say, input.state === "mati" ? `Kamera ${place} belum dinyalakan`
      : input.state === "menyiapkan" ? `${input.camera}: ${input.text.charAt(0).toLowerCase()}${input.text.slice(1)}`
      : input.state === "nyala" ? "Menunggu gambar" : `${input.camera}: ${input.text}`);
    if (input.state === "nyala" || (input.state === "menyiapkan" && !/pilih kamera lain/.test(input.text))) return undefined;
    $(".mati-aksi").hidden = false;
    const btn = $("[data-nyala]");
    const off = ["mati", "gagal"].includes(input.state);  // selain ini kameranya masih dicoba terus, jadi cukup tawarkan gantinya
    const last = d.inputs.some((i) => i.node !== d.node && i.camera === input.last) ? null : input.last;  // sudah dipakai titik lain
    btn.hidden = !off;
    btn.dataset.camera = last ?? "";
    text(btn, last ? `Nyalakan ${last}` : "Pilih kamera");
    $("[data-pilih]").hidden = off && !last;
    return undefined;
  }

  // Gambar dipotong supaya memenuhi bingkai, jadi kotak orang di tepi bisa mulai di luar bingkai. Namanya digeser masuk.
  function keepInside(nama) {
    nama.style.translate = "";
    const frame = $(".gambar").getBoundingClientRect(), r = nama.getBoundingClientRect(), gap = 8;
    const dx = Math.max(frame.left + gap - r.left, Math.min(0, frame.right - gap - r.right));
    if (dx) nama.style.translate = `${dx}px`;
  }

  function renderBoxes(container, items, doubt) {
    sync(container, items, () => html(`<div class="kotak"><span class="nama"></span></div>`), (el, { person, box }, i) => {
      const [a, b, c, d] = box;
      const lack = person.lack || [];
      el.className = `kotak${lack.length ? " kurang" : ""}`;
      Object.assign(el.style, { left: `${a * 100}%`, top: `${b * 100}%`, width: `${(c - a) * 100}%`, height: `${(d - b) * 100}%` });
      const nama = el.querySelector(".nama");
      nama.className = `nama${b < 0.07 || items.length > 3 ? " dalam" : ""}${lack.length > 1 && items.length > 1 && i === 0 ? " kekiri" : ""}`;
      text(nama, items.length > 3 ? i + 1 : lack.length ? `Tanpa ${lack.map((k) => APD_NAME[k] || k).join(" dan ")}` : doubt || "Lengkap");
      keepInside(nama);
    });
  }

  function renderLiveBoxes(marks) {
    const inside = marks.filter((m) => m.in).sort((a, b) => a.box[0] + a.box[2] - b.box[0] - b.box[2]);
    const items = marks.filter((m) => m.in).map((m) => {
      const lack = [!m.helmet && "helmet", !m.vest && "vest"].filter(Boolean);
      const num = inside.length > 3 ? `${inside.indexOf(m) + 1}. ` : "";
      return {
        box: m.box,
        lack,
        wait: !!m.wait,
        label: num ? num.slice(0, -2) : (m.wait ? "Diperiksa" : lack.length ? `Tanpa ${lack.map((k) => APD_NAME[k]).join(" dan ")}` : lastData?.doubt || "Lengkap"),
      };
    });
    sync($(".boxes"), items, () => html(`<div class="kotak"><span class="nama"></span></div>`), (el, item) => {
      const [a, b, c, d] = item.box;
      el.className = `kotak${item.lack.length && !item.wait ? " kurang" : ""}`;
      Object.assign(el.style, { left: `${a * 100}%`, top: `${b * 100}%`, width: `${(c - a) * 100}%`, height: `${(d - b) * 100}%` });
      const nama = el.querySelector(".nama");
      nama.className = `nama${b < 0.07 ? " dalam" : ""}`;  // angka tetap di luar: kotak dari kamera bisa sangat kecil
      text(nama, item.label);
      keepInside(nama);
    });
  }

  function renderPeople(d) {
    const slot = $(".rak-orang");
    const disruption = isDisrupted(d);
    const people = disruption ? [] : (d.people || []);
    const sig = disruption
      ? "DISRUPTION"
      : `${d.doubt || ""}|${people.map((p) => `${p.side || ""}:${p.helmet ? 1 : 0}${p.vest ? 1 : 0}`).join(",")}`;

    // Jangan bangun ulang elemen kalau isinya sama: menjaga animasi "kembali" tidak terpotong data SSE berikutnya.
    if (sig === lastPeopleSig) return;
    lastPeopleSig = sig;

    const curMissing = new Set();
    for (const p of people) {
      if (!p.helmet) curMissing.add("helmet");
      if (!p.vest) curMissing.add("vest");
    }
    const apdState = (kind, has, force) => {
      if (force) return force;
      if (!has) return "hilang";
      return prevMissing.has(kind) && !curMissing.has(kind) ? "kembali" : "ada";
    };

    if (disruption) {
      slot.replaceChildren();
      prevMissing = curMissing;
      return;
    }

    if (!people.length) {
      const row = html(`<div class="satu"></div>`);
      row.append(apdNode("helmet", "belum"), apdNode("vest", "belum"));
      slot.replaceChildren(row);
      prevMissing = curMissing;
      return;
    }

    if (people.length === 1) {
      const p = people[0];
      const force = d.doubt && !p.lack.length ? "belum" : null;
      const row = html(`<div class="satu"></div>`);
      row.append(apdNode("helmet", apdState("helmet", p.helmet, force)), apdNode("vest", apdState("vest", p.vest, force)));
      slot.replaceChildren(row);
      prevMissing = curMissing;
      return;
    }

    // Lebih dari 3 orang: tampilkan yang kurang dulu, paling banyak 2 baris, lalu "dan N orang lain lengkap".
    if (people.length > 3) {
      const bad = people.filter((p) => p.lack.length);
      const ok = people.filter((p) => !p.lack.length);
      if (!bad.length) {
        const row = html(`<div class="satu"></div>`);
        const force = d.doubt ? "belum" : null;
        row.append(apdNode("helmet", apdState("helmet", true, force)), apdNode("vest", apdState("vest", true, force)));
        const note = html(`<p class="orang-lain"></p>`);
        text(note, `${people.length} orang di area, semua ${d.doubt ? "belum pasti" : "lengkap"}`);
        slot.replaceChildren(row, note);
        prevMissing = curMissing;
        return;
      }
      const ul = html(`<ul class="orang"></ul>`);
      // Yang kurang paling banyak didahulukan, lalu tetap disusun dari kiri ke kanan.
      const shown = [...bad].sort((a, b) => b.lack.length - a.lack.length).slice(0, 2).sort((a, b) => bad.indexOf(a) - bad.indexOf(b));
      for (const p of shown) ul.append(personRow(sideLabel(p.side), p, null, apdState));
      const rest = bad.filter((p) => !shown.includes(p));
      const parts = [];
      // Sampai tiga orang lagi masih disebut satu per satu; lebih dari itu jumlahnya saja supaya panelnya tidak penuh.
      const numbered = rest.length <= 3 && rest.every((p) => p.side);
      for (const lack of numbered ? new Set(rest.map((p) => lackText(p.lack))) : []) {
        const who = rest.filter((p) => lackText(p.lack) === lack).map((p) => p.side.match(/\d+/)?.[0]);
        parts.push(`Nomor ${who.join(" dan ")} ${lack}`);
      }
      if (!numbered) parts.push(`${rest.length} orang lain belum lengkap`);
      if (ok.length > 0) parts.push(`${ok.length} orang ${d.doubt ? "belum pasti" : "lengkap"}`);
      const nodes = [ul];
      if (parts.length) {
        const note = html(`<p class="orang-lain"></p>`);
        text(note, parts.join(", "));
        nodes.push(note);
      }
      slot.replaceChildren(...nodes);
      prevMissing = curMissing;
      return;
    }

    const ul = html(`<ul class="orang"></ul>`);
    people.forEach((p, i) => {
      const label = sideLabel(p.side) || (people.length === 2 ? ["Kiri", "Kanan"][i] : `Ke-${i + 1} dari kiri`);
      const force = d.doubt && !p.lack.length ? "belum" : null;
      ul.append(personRow(label, p, force, apdState));
    });
    slot.replaceChildren(ul);
    prevMissing = curMissing;
  }

  function personRow(label, p, forceState, apdState) {
    const li = html(`<li><span><span class="orang-nama"></span><b></b></span></li>`);
    text(li.querySelector(".orang-nama"), label);
    const lack = [!p.helmet && "helm", !p.vest && "rompi"].filter(Boolean);
    text(li.querySelector("b"), forceState === "belum" ? "Belum pasti" : lack.length ? `Tanpa ${lack.join(" dan ")}` : "Lengkap");
    li.append(
      apdNode("helmet", apdState("helmet", p.helmet, forceState)),
      apdNode("vest", apdState("vest", p.vest, forceState)),
    );
    return li;
  }

  function renderFooter(d) {
    const box = $(".isilajur");
    if (d.mode === "gate") {
      if (!box.querySelector(".palang")) {
        box.replaceChildren(html(`<div class="lajur-gerbang"><div class="palang"></div><div class="tiang"></div><p class="kata"></p></div>`));
      }
      const pos = d.gate.position;
      let kata = d.moved ? "Tidak ada alat di gerbang" : "Posisi palang tidak diketahui";
      if (pos === "open") {
        kata = d.timer ? `Palang terbuka, menutup dalam ${d.timer.value} detik` : "Palang terbuka";
      } else if (pos === "closed") {
        kata = "Palang tertutup";
      }
      text(box.querySelector(".kata"), kata);
      return;
    }
    renderZoneTimeline(d, d.zone.seconds);
  }

  function renderZoneTimeline(d, seconds) {
    const box = $(".isilajur");
    const z = d.zone;
    if (!z.known) {
      const msg = d.board.tone === "fault" ? "Hitungan berhenti selama kamera mati" : d.moved ? "Tidak ada alat di zona" : "Status zona tidak diketahui";
      if (!box.querySelector(".tenang")) box.replaceChildren(html(`<p class="tenang"></p>`));
      text(box.querySelector(".tenang"), msg);
      return;
    }
    if (!seconds || seconds <= 0) {
      if (!box.querySelector(".tenang")) box.replaceChildren(html(`<p class="tenang"></p>`));
      text(box.querySelector(".tenang"), "Tidak ada pelanggaran berjalan");
      return;
    }

    const warnAt = Math.round(z.warn);
    const alarmAt = Math.round(z.alarm);
    const shown = Math.max(1, Math.floor(seconds));
    const full = alarmAt * 2;  // skala tetap, supaya batas 3 dan 8 detik tidak bergeser; lewat dari itu garisnya penuh

    if (!box.querySelector(".waktu")) {
      box.replaceChildren(html(`<div class="waktu"><div class="garisw" role="img"><i class="isi r0"></i><i class="isi w r1"></i><i class="isi a r2"></i><i class="batasw nol"><span>Mulai melanggar</span></i><i class="batasw w"><span></span></i><i class="batasw a"><span></span></i></div></div>`));
    }
    const bar = box.querySelector(".garisw");
    bar.setAttribute("aria-label", `Sudah ${shown} detik. Peringatan di detik ${warnAt}, alarm di detik ${alarmAt}`);
    const seg = (el, from, to) => {
      const active = shown > from;
      el.hidden = !active;
      if (active) {
        el.style.setProperty("--d", String(from / full));
        el.style.setProperty("--p", String(Math.min(shown, to) / full));
      }
    };
    // Alarm yang menyala sebelum detik 8 berarti helm dan rompi sama-sama tidak ada, jadi threshold-nya tidak digambar.
    // Dihitung server dari kapan alarmnya menyala, bukan dari orang di gambar: orangnya bisa sudah memakai salah satu.
    const early = z.early !== null;
    bar.classList.toggle("langsung", early);
    bar.querySelector(".batasw.nol").hidden = early;
    if (early) {
      bar.setAttribute("aria-label", `Sudah ${shown} detik. Tanpa helm dan rompi, langsung alarm`);
      seg(bar.querySelector(".r0"), full, full);
      seg(bar.querySelector(".r1"), full, full);
      seg(bar.querySelector(".r2"), 0, full);
      bar.querySelector(".batasw.w").hidden = true;
      bar.querySelector(".batasw.a").style.setProperty("--p", "0");
      text(bar.querySelector(".batasw.a span"), "Tanpa helm dan rompi, langsung alarm");
      return;
    }
    bar.querySelector(".batasw.w").hidden = false;

    // Ruas: 0..warn tinta, warn..alarm kuning, >alarm merah (sesuai d/zona.html)
    seg(bar.querySelector(".r0"), 0, warnAt);
    seg(bar.querySelector(".r1"), warnAt, alarmAt);
    seg(bar.querySelector(".r2"), alarmAt, full);

    const bw = bar.querySelector(".batasw.w");
    bw.style.setProperty("--p", String(warnAt / full));
    text(bw.querySelector("span"), `${warnAt} detik, peringatan`);
    const ba = bar.querySelector(".batasw.a");
    ba.style.setProperty("--p", String(alarmAt / full));
    text(ba.querySelector("span"), `${alarmAt} detik, alarm`);
  }

  function showDetails(d, { refresh = false } = {}) {
    const dlg = actions.host.querySelector("dialog.lembar");
    if (refresh && (!dlg?.open || !detailsOpen)) {
      detailsOpen = false;
      return;
    }
    const body = document.createElement("div");

    const tbl = html(`<table><tbody></tbody></table>`);
    const tb = tbl.querySelector("tbody");
    const addRow = (k, v) => {
      const tr = html(`<tr><td></td><td></td></tr>`);
      text(tr.children[0], k);
      text(tr.children[1], v);
      tb.append(tr);
    };

    const dev = d.device;
    addRow("Alat", dev.known ? "Tersambung" : (dev.age || "Tidak diketahui"));
    const own = d.inputs?.find((i) => i.node === d.node);
    const cam = own?.state === "gagal" ? null : own?.camera;
    addRow("Kamera", [cam, d.camera.live ? (d.fps !== null ? `${d.fps} FPS` : "Aktif") : "tidak ada gambar"].filter(Boolean).join(", "));
    addRow("Cahaya gambar", d.camera.light ?? "Tidak diketahui");
    addRow("Lampu", dev.known ? `${LED_NAME[dev.led] ?? "Mati"}${dev.blink ? ", berkedip" : ""}` : "Tidak diketahui");
    if (d.mode === "gate") addRow("Palang", dev.known ? (dev.servo ?? "Tidak diketahui") : "Tidak diketahui");
    addRow("Buzzer", dev.known ? (dev.buzzer ?? "Tidak diketahui") : "Tidak diketahui");

    const oledTr = html(`<tr><td>Tulisan di alat</td><td></td></tr>`);
    if (dev.known && dev.oled?.length) {
      const lines = dev.oled.filter(Boolean);
      lines.forEach((line, i) => {
        if (i) oledTr.children[1].append(document.createElement("br"));
        oledTr.children[1].append(document.createTextNode(line));
      });
    } else {
      text(oledTr.children[1], "Tidak diketahui");
    }
    tb.append(oledTr);
    body.append(tbl);

    const m = d.model;
    const mh = html(`<h3></h3>`);
    text(mh, `Prediksi model: ${(m.cls ?? "belum ada data").toLowerCase()}`);
    body.append(mh);

    const ptbl = html(`<table class="angka"><tbody></tbody></table>`);
    const ptb = ptbl.querySelector("tbody");
    for (const p of m.probs || []) {
      const tr = html(`<tr><td></td><td></td></tr>`);
      text(tr.children[0], p.label);
      text(tr.children[1], p.pct === null ? "Tidak diketahui" : `${p.pct}%`);
      ptb.append(tr);
    }
    body.append(ptbl);

    if (d.explain?.rows?.length) {
      const eh = html(`<h3>Yang paling menentukan</h3>`);
      const etbl = html(`<table class="angka"><tbody></tbody></table>`);
      for (const r of d.explain.rows.slice(0, 3)) {
        const tr = html(`<tr><td></td><td></td></tr>`);
        text(tr.children[0], r.say);
        text(tr.children[1], r.pro ? "menguatkan" : "melemahkan");
        etbl.querySelector("tbody").append(tr);
      }
      body.append(eh, etbl);
    }

    const rh = html(`<h3>Kejadian terakhir</h3>`);
    const rtbl = html(`<table><tbody></tbody></table>`);
    if (!d.recent?.length) {
      const tr = html(`<tr><td></td></tr>`);
      text(tr.firstElementChild, `Belum ada sejak pukul ${d.since}`);
      rtbl.querySelector("tbody").append(tr);
    } else {
      for (const ev of d.recent) {
        const tr = html(`<tr><td></td><td></td></tr>`);
        text(tr.children[0], ev.time);
        text(tr.children[1], ev.what ? `${ev.label}, ${ev.what}` : ev.label);
        rtbl.querySelector("tbody").append(tr);
      }
    }
    body.append(rh, rtbl);

    const linkWrap = html(`<p class="rinci-taut"><span class="rinci-model"></span><button type="button" class="taut">Seberapa bisa dipercaya?</button></p>`);
    const meta = [m.name, m.score, m.shift].filter(Boolean).join(". ");
    text(linkWrap.querySelector(".rinci-model"), meta ? `${meta}. ` : "");
    linkWrap.querySelector("button").addEventListener("click", () => {
      actions.host.querySelector("dialog.lembar")?.close();
      actions.go("model");
    });
    body.append(linkWrap);

    lastDetailsDraw = Date.now();
    if (refresh && dlg?.open) {
      const lisi = dlg.querySelector(".lisi");
      const scrollTop = lisi.scrollTop;
      const keepFocus = lisi.contains(actions.host.activeElement) && actions.host.activeElement?.matches("button.taut");
      lisi.replaceChildren(body);
      lisi.scrollTop = scrollTop;
      if (keepFocus) linkWrap.querySelector("button")?.focus({ preventScroll: true });
      return;
    }

    const opened = openDrawer(actions.host, { title: "Rincian", body });
    detailsOpen = true;
    opened.addEventListener("close", () => { detailsOpen = false; }, { once: true });
  }
}

function sideLabel(side) {
  if (!side) return "";
  return side.charAt(0).toUpperCase() + side.slice(1);
}
