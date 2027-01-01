// Halaman Model (mengikuti d/model.html): semua kalimat dan angka datang dari metrics.json lewat recap.model_page.
// Semua gambar test set yang kurang APD adalah cekungan gelap; palang memisahkan yang ketahuan dari yang terlewat.
// "Orang baru belum pernah diuji" dan "Aturan lama masih lebih sering benar" langsung terlihat tanpa klik.
import { comma, html, openDrawer, text } from "./dom.js";

const REFRESH_MS = 15000;

const MARKUP = `
<main class="model-wrap lapor">
  <div class="atas">
    <div>
      <h1></h1>
      <p class="sub"></p>
    </div>
  </div>
  <section class="papan"></section>
  <div class="fakta">
    <p id="baru"><b></b><small></small></p>
    <p id="lama"><b></b><small></small></p>
    <p id="tahan"><b></b><small></small></p>
    <div class="ujung">
      <button type="button" class="tombol" id="rinci">Rincian uji</button>
    </div>
  </div>
</main>`;

export function createModel(actions) {
  const root = html(MARKUP);
  const $ = (sel) => root.querySelector(sel);

  let on = false;
  let timer = 0;
  let current = null;
  let asked = 0;
  let lastMobile = matchMedia("(max-width: 760px)").matches;

  $("#rinci").addEventListener("click", () => {
    if (current?.ready) openTestDetails(current);
  });

  const onResize = () => {
    const m = matchMedia("(max-width: 760px)").matches;
    if (m !== lastMobile) {
      lastMobile = m;
      if (current?.ready) draw(current);
    }
  };
  addEventListener("resize", onResize);

  return {
    root,
    active(v) {
      if (v === on) return;
      on = v;
      if (v) refresh();
      else clearTimeout(timer);
    },
    refresh,
    stop() {
      on = false;
      clearTimeout(timer);
      removeEventListener("resize", onResize);
    },
  };

  async function refresh() {
    clearTimeout(timer);
    if (!on) return;
    const mine = ++asked;
    const mode = actions.mode();
    const data = await fetch(`/iris/model?mode=${mode}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!on || mine !== asked) return;
    if (data) {
      current = data;
      draw(data);
    }
    timer = setTimeout(refresh, REFRESH_MS);
  }

  function draw(d) {
    $("#rinci").hidden = !d.ready;
    if (!d.ready) {
      text($("h1"), "Belum ada hasil evaluasi");
      text($(".sub"), "File metrics.json belum tersedia atau belum lengkap.");
      $(".papan").replaceChildren(html(`<p class="hampa">Jalankan training/train_classifier.py untuk membuat evaluasi model.</p>`));
      for (const id of ["#baru", "#lama", "#tahan"]) $(id).hidden = true;
      return;
    }

    const totalBad = d.bad_total ?? 0;
    const missed = d.missed ?? 0;
    const per100 = totalBad > 0 ? Math.round((100 * missed) / totalBad) : 0;
    const mobile = matchMedia("(max-width: 760px)").matches;

    text($("h1"), missed > 0 ? `Sekitar ${per100} dari 100 gambar pelanggaran masih terlewat` : "Tidak ada gambar pelanggaran yang terlewat di test set");
    text($(".sub"), `Hasil uji asli${d.tested_at ? `, ${d.tested_at}` : ""}: ${missed} dari ${totalBad} gambar orang tanpa helm atau rompi. Tetap lihat orangnya.`);

    const board = $(".papan");
    // Satu tanda = satu orang tanpa helm atau rompi, 100 tanda total.
    const defs = html(`<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><g id="iris-hk"><circle cx="13" cy="8" r="7.5"/><path d="M1 39V29a11 11 0 0 1 11-11h2a11 11 0 0 1 11 11v10z"/></g></defs></svg>`);
    const uji = html(`<div class="uji"><div class="kelompok k-ketahuan"><p><b></b><span> gambar ketahuan</span></p></div><div class="batas" aria-hidden="true"></div><div class="kelompok k-lolos"><p><b></b><span> gambar dikira lengkap</span></p></div></div>`);
    text(uji.querySelector(".k-ketahuan b"), String(100 - per100));
    uji.querySelector(".k-ketahuan").append(swarmSvg(100 - per100, 4, mobile ? 13 : 0, `${100 - per100} dari 100 gambar pelanggaran ketahuan`));
    text(uji.querySelector(".k-lolos b"), String(per100));
    uji.querySelector(".k-lolos").append(swarmSvg(per100, 4, mobile ? 13 : per100 <= 12 ? 3 : 0, `${per100} dari 100 gambar pelanggaran terlewat, dikira lengkap`));
    board.replaceChildren(defs, uji);

    // Tiga fakta langsung terlihat tanpa klik (semua dari metrics.json, tidak ada angka ditulis mati).
    const baru = $("#baru");
    baru.hidden = !d.split_same_people;
    if (d.split_same_people) {
      text(baru.querySelector("b"), "Orang baru belum pernah diuji");
      text(
        baru.querySelector("small"),
        d.people_count
          ? `Baru ${d.people_count} orang, dan semuanya juga dipakai melatih`
          : "Orang di test set juga ada di training set",
      );
    }

    const lama = $("#lama");
    const used = (d.compare || []).find((c) => c.used);
    const rule = (d.compare || []).find((c) => c.name.startsWith("Aturan"));
    const hasCompare = used && rule && typeof used.values?.[0] === "number" && typeof rule.values?.[0] === "number";
    lama.hidden = !hasCompare;
    if (hasCompare) {
      const rule100 = Math.round(rule.values[0] * 100);
      const used100 = Math.round(used.values[0] * 100);
      text(lama.querySelector("b"), rule100 > used100 ? "Aturan lama masih lebih sering benar" : "Model sekarang lebih sering benar");
      text(lama.querySelector("small"), `${rule100} lawan ${used100} dari 100${rule100 > used100 ? ", tapi tidak bisa menyebut seberapa yakin" : ""}`);
    }

    const tahan = $("#tahan");
    const hasFalse = d.false_alarm !== null && d.ok_total !== null;
    tahan.hidden = !hasFalse;
    if (hasFalse) {
      text(tahan.querySelector("b"), "APD lengkap pun kadang tertahan");
      text(tahan.querySelector("small"), `${d.false_alarm} dari ${d.ok_total} gambar test set. Minta menghadap kamera lagi`);
    }
  }

  function openTestDetails(d) {
    const body = document.createElement("div");

    const intro = html(`<p></p>`);
    text(intro, `${d.tested_at ? `Diuji ${d.tested_at}. ` : ""}${d.right} dari ${d.total} gambar diprediksi benar.`);
    body.append(intro);

    const h1 = html(`<h3>Confusion matrix</h3>`);
    const mat = html(`<table class="angka"><thead><tr class="induk"><th></th><th>Prediksi model</th></tr><tr><th>Label asli</th></tr></thead><tbody></tbody></table>`);
    mat.querySelector(".induk th:last-child").colSpan = d.classes.length;
    const headTr = mat.querySelector("thead tr:last-child");
    for (const c of d.classes) {
      const th = document.createElement("th");
      text(th, c);
      headTr.append(th);
    }
    const tb = mat.querySelector("tbody");
    d.matrix.forEach((row, i) => {
      const tr = document.createElement("tr");
      const tdName = document.createElement("td");
      text(tdName, d.classes[i]);
      tr.append(tdName);
      row.forEach((v, j) => {
        const td = document.createElement("td");
        if (i === j) {
          const b = document.createElement("b");
          text(b, String(v));
          td.append(b);
        } else {
          text(td, String(v));
          if (j === d.ok_at && v > 0) td.className = "bahaya";
        }
        tr.append(td);
      });
      tb.append(tr);
    });
    const note = html(`<p class="rinci-ket">Kotak gelap: APD kurang tapi dikira lengkap.</p>`);
    body.append(h1, mat, note);
    if (d.weakest) {
      const weak = html(`<p class="rinci-ket"></p>`);
      text(weak, d.weakest);
      body.append(weak);
    }

    const h2 = html(`<h3>Dibandingkan cara lain</h3>`);
    const cmp = html(`<table class="angka"><thead><tr><th>Cara</th><th>Akurasi</th><th>F1</th></tr></thead><tbody></tbody></table>`);
    const sorted = [...(d.compare || [])].sort((a, b) => (b.values?.[0] ?? -1) - (a.values?.[0] ?? -1));
    for (const c of sorted) {
      const tr = document.createElement("tr");
      const nameTd = document.createElement("td");
      if (c.used) {
        const b = document.createElement("b");
        text(b, `${c.name}, dipakai`);
        nameTd.append(b);
      } else {
        text(nameTd, c.name);
      }
      const accTd = document.createElement("td");
      const f1Td = document.createElement("td");
      text(accTd, typeof c.values?.[0] === "number" ? comma(c.values[0], 3) : "–");
      text(f1Td, typeof c.values?.[3] === "number" ? comma(c.values[3], 3) : "–");
      tr.append(nameTd, accTd, f1Td);
      cmp.querySelector("tbody").append(tr);
    }
    body.append(h2, cmp);

    const h3 = html(`<h3>Catatan</h3>`);
    body.append(h3);
    for (const line of [...(d.lines || []), d.basis, d.reason].filter(Boolean)) {
      const p = html(`<p class="rinci-catatan"></p>`);
      text(p, line);
      body.append(p);
    }

    const reportLink = html(`<p class="rinci-taut"><a class="taut" href="/iris/model/laporan" target="_blank" rel="noopener">Buka laporan lengkap (metrics.md)</a></p>`);
    body.append(reportLink);

    openDrawer(actions.host, { title: "Rincian uji", body });
  }
}

function swarmSvg(n, rows, cols, ariaLabel) {
  const count = Math.max(0, n);
  const w = 32;
  const h = 50;
  const B = cols ? Math.max(cols < 13 ? rows : 1, Math.ceil(count / cols)) : rows; // tinggi sama supaya ukuran orangnya sama
  const widthCols = cols || Math.max(1, Math.ceil(count / B));
  let uses = "";
  for (let i = 0; i < count; i++) {
    const x = cols ? i % cols : Math.floor(i / B);
    const y = cols ? Math.floor(i / cols) : i % B;
    uses += `<use href="#iris-hk" x="${x * w}" y="${y * h}"/>`;
  }
  const svg = html(`<svg viewBox="0 0 ${widthCols * w - 6} ${B * h - 11}" role="img"><g fill="var(--lubang)">${uses}</g></svg>`);
  svg.setAttribute("aria-label", ariaLabel);
  return svg;
}
