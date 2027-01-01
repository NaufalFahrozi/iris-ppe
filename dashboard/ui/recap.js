// Halaman Rekap K3 (mengikuti d/rekap.html revisi 26 Des): dua rak (satu per lokasi), tiap jam satu papan,
// tiap cekungan satu APD yang tidak dipakai, satu alas putih bergeser menandai temuan yang dipilih,
// dua fakta (jumlah & porsi gerbang tanpa kata membaik/memburuk), "Semua catatan", dan "Download CSV".
import { APD_NAME, apdNode, helmetSilhouettePath, html, openDrawer, sync, text, vestSilhouettePath } from "./dom.js";

const REFRESH_MS = 10000;
const JENIS = ["helmet", "vest"];
const LEBAR = { helmet: 1.16, vest: 0.9 };
const SELA = 0.5;
const VB = { helmet: [240, 152], vest: [200, 228] };
const SPAN_OPTIONS = [
  ["hari", "Hari ini"],
  ["kemarin", "Kemarin"],
  ["7", "7 hari terakhir"],
  ["14", "14 hari terakhir"],
  ["30", "30 hari terakhir"],
  ["sesi", "30 menit"],
  ["semua", "Semua"],
  ["tanggal", "Pilih tanggal"],
];
const PART_OPTIONS = [
  ["", "Semua jam"],
  ["pagi", "Pagi, sebelum 11"],
  ["siang", "Siang, 11 sampai 14.59"],
  ["sore", "Sore, mulai 15"],
];
const APD_OPTIONS = [
  ["", "Semua APD"],
  ["helmet", "Tanpa helm"],
  ["vest", "Tanpa rompi"],
];

const MARKUP = `
<main class="rekap-wrap lapor">
  <div class="atas">
    <div>
      <h1></h1>
      <p class="sub"></p>
    </div>
    <div class="saringan">
      <label><span class="sr">Rentang waktu</span><select id="rentang"></select></label>
      <input type="date" id="tanggal" aria-label="Tanggal" hidden>
      <label class="pilih-lokasi"><span class="sr">Lokasi</span><select id="lokasi"></select></label>
    </div>
  </div>
  <section class="papan" aria-live="polite"></section>
  <div class="fakta">
    <button type="button" class="lain" hidden><b></b><small></small></button>
    <button type="button" id="jumlah"><b></b><small></small></button>
    <p id="porsi" hidden><b></b><small></small></p>
    <div class="ujung">
      <button type="button" class="tombol" id="semua">Semua catatan</button>
      <a class="taut" id="csv" download>Download CSV</a>
    </div>
  </div>
</main>`;

export function createRecap(actions) {
  const root = html(MARKUP);
  const $ = (sel) => root.querySelector(sel);

  let span = "7";
  let date = "";
  let where = "semua";
  let pickIndex = 0;
  let on = false;
  let timer = 0;
  let asked = 0;
  let current = null;
  let lastShelfSig = "";
  let lastMarkSig = "";
  let lastWidth = innerWidth;

  const selSpan = $("#rentang");
  const inpDate = $("#tanggal");
  const selWhere = $("#lokasi");

  for (const [val, label] of SPAN_OPTIONS) {
    const opt = document.createElement("option");
    opt.value = val;
    text(opt, label);
    selSpan.append(opt);
  }
  selSpan.value = span;

  for (const [val, label] of [["semua", "Semua lokasi"], ...actions.nodes.map((n) => [n.id, n.title])]) {
    const opt = document.createElement("option");
    opt.value = val;
    text(opt, label);
    selWhere.append(opt);
  }
  selWhere.value = where;
  $(".pilih-lokasi").hidden = actions.nodes.length < 2;

  const onFilter = () => {
    span = selSpan.value;
    inpDate.hidden = span !== "tanggal";
    if (span === "tanggal" && !inpDate.value && current?.date_bounds?.max) {
      inpDate.value = current.date_bounds.max;
    }
    date = inpDate.value;
    where = selWhere.value;
    pickIndex = 0;
    lastShelfSig = "";
    lastMarkSig = "";
    refresh();
  };
  selSpan.addEventListener("change", onFilter);
  inpDate.addEventListener("change", onFilter);
  selWhere.addEventListener("change", onFilter);

  $("#jumlah").addEventListener("click", () => {
    if (current) openDailyChart(current);
  });

  $("#semua").addEventListener("click", () => {
    openNotes({ title: "Semua catatan", full: true, initWhere: where, initApd: "", initHour: null });
  });

  const onResize = () => {
    if (!on || !current || !current.violations_total) return;
    if (innerWidth === lastWidth && innerWidth < 761) return;
    lastWidth = innerWidth;
    lastShelfSig = "";
    lastMarkSig = "";
    draw(current);
  };
  addEventListener("resize", onResize);

  return {
    root,
    active(v) {
      if (v === on) return;
      on = v;
      if (v) {
        lastShelfSig = "";
        lastMarkSig = "";
        refresh();
      } else {
        clearTimeout(timer);
      }
    },
    refresh() {
      lastShelfSig = "";
      lastMarkSig = "";
      refresh();
    },
    stop() {
      on = false;
      clearTimeout(timer);
      removeEventListener("resize", onResize);
    },
  };

  function buildParams(extra = {}) {
    const p = new URLSearchParams({ span, where: extra.where ?? where, mode: actions.mode() });
    if (span === "tanggal" && date) p.set("date", date);
    if (extra.part) p.set("part", extra.part);
    if (extra.apd) p.set("apd", extra.apd);
    if (extra.hour !== undefined && extra.hour !== null && extra.hour !== "") p.set("hour", String(extra.hour));
    return p;
  }

  async function refresh() {
    clearTimeout(timer);
    if (!on) return;
    const mine = ++asked;
    const params = buildParams();
    $("#csv").href = `/iris/csv/pelanggaran?${params}`;
    const data = await fetch(`/iris/recap?${params}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (mine !== asked || !on) return;
    if (data) {
      current = data;
      draw(data);
    }
    timer = setTimeout(refresh, REFRESH_MS);
  }

  function draw(d) {
    if (d.date_bounds) {
      inpDate.min = d.date_bounds.min;
      inpDate.max = d.date_bounds.max;
      if (!inpDate.value) inpDate.value = d.date_bounds.max;
    }

    drawFacts(d);

    const list = d.findings || [];
    if (pickIndex >= list.length) pickIndex = 0;

    if (d.violations_total === 0) {
      if (d.count > 0) tenang(d, "Tidak ada yang perlu dibereskan", "Semua helm dan rompi lengkap", true);
      else tenang(d, "Belum ada data", "Pilih rentang lain", false);
    } else if (!list.length) {
      // Rentang beberapa hari mencari pola antarhari (findings di recap.py), jadi banyak kejadian dalam sehari belum jadi temuan.
      const sehari = ["hari", "kemarin", "tanggal", "sesi"].includes(d.span);
      if (sehari) tenang(d, "Tidak ada pelanggaran yang terulang", `Hanya ${d.violations_total} kejadian terpisah, ada di Semua catatan`, true);
      else tenang(d, "Belum ada pola antarhari", `${d.violations_total} pelanggaran tercatat. Pola dihitung kalau terulang di hari berbeda, minimal 3 kali di jam yang sama`, true);
    } else {
      rak(d);
      papan(d);
    }
  }

  function drawFacts(d) {
    const cmp = d.compare || { total: d.violations_total, prev_total: null, prev_label: "", gate_denied: 0, gate_total: 0, gate_pct: null };
    text($("#jumlah b"), `${cmp.total} pelanggaran`);
    const jSmall = $("#jumlah small");
    const cmpText = cmp.prev_total !== null ? `${cmp.prev_label} ${cmp.prev_total}` : "belum ada pembanding";
    const uLink = document.createElement("u");
    text(uLink, "Grafik per hari");
    jSmall.replaceChildren(document.createTextNode(`${cmpText}. `), uLink);

    const porsi = $("#porsi");
    const showGate = where !== "zoneA" && cmp.gate_total > 0;
    porsi.hidden = !showGate;
    if (showGate) {
      text(porsi.querySelector("b"), `${cmp.gate_denied} dari ${cmp.gate_total} ditolak di gerbang, ${cmp.gate_pct}%`);
      text(
        porsi.querySelector("small"),
        cmp.prev_gate_total ? `${cmp.prev_label} ${cmp.prev_gate_denied} dari ${cmp.prev_gate_total}, ${cmp.prev_gate_pct}%` : "belum ada pembanding",
      );
    }
  }

  // Bangun rak hanya saat data raknya berubah (menghindari kedipan dan lompatan alas putih saat polling).
  function rak(d) {
    const shelves = d.shelves || [];
    const sig = JSON.stringify(shelves);
    if (sig === lastShelfSig && $(".papan .raks")) return;
    lastShelfSig = sig;
    lastMarkSig = "";

    const board = $(".papan");
    const judul = html(`<p class="judul">Satu gambar, satu APD yang tidak dipakai. Satu kejadian bisa dua</p>`);
    const lihat = html(`<button type="button" class="taut lihat"></button>`);
    const alas = html(`<i class="alas" hidden></i>`);
    const raks = html(`<div class="raks"></div>`);

    for (const s of shelves) {
      const sec = html(`<section class="rak"><h2></h2><ul></ul></section>`);
      sec.dataset.l = s.node;
      text(sec.querySelector("h2"), s.title);
      const ul = sec.querySelector("ul");
      for (const h of s.hours) {
        const li = html(`<li><span class="jam"></span></li>`);
        li.dataset.j = String(h.hour);
        if (h.pending) li.classList.add("belum");
        text(li.querySelector(".jam"), h.label);
        ul.append(li);
      }
      raks.append(sec);
    }
    board.replaceChildren(judul, lihat, alas, raks);

    const firstRow = board.querySelector(".rak li");
    const firstJam = board.querySelector(".rak .jam");
    if (!firstRow || !firstJam) return;
    const baris = firstRow.getBoundingClientRect();
    const W = Math.max(40, baris.width - firstJam.getBoundingClientRect().width - 24);
    const items = shelves.flatMap((s) => s.hours.map((h) => ({ node: s.node, title: s.title, ...h })));
    const scaleCandidates = items.map((x) => {
      const units = x.helmet * LEBAR.helmet + x.vest * LEBAR.vest + (x.helmet && x.vest ? SELA : 0);
      return units > 0 ? W / units : 999;
    });
    const s = Math.max(3, Math.min((baris.height - 8) / 0.9, ...scaleCandidates));

    for (const x of items) {
      if (!x.helmet && !x.vest) continue;
      const btn = html(`<button type="button"></button>`);
      btn.style.gap = `${s * SELA}px`;
      const parts = JENIS.filter((a) => x[a]).map((a) => `${x[a]} kali tanpa ${APD_NAME[a]}`);
      btn.setAttribute("aria-label", `${x.title} jam ${x.hour}: ${parts.join(", ")}. Lihat kejadiannya`);
      for (const a of JENIS) {
        if (!x[a]) continue;
        const wrap = html(`<span class="tum"></span>`);
        wrap.dataset.a = a;
        wrap.append(jajar(a, x[a], s));
        btn.append(wrap);
      }
      btn.addEventListener("click", () => {
        openNotes({
          title: `${x.title}, jam ${x.hour} sampai ${x.hour + 1}`,
          full: false,
          initWhere: x.node,
          initApd: "",
          initHour: x.hour,
        });
      });
      board.querySelector(`.rak[data-l="${x.node}"] li[data-j="${x.hour}"]`)?.append(btn);
    }
  }

  // Alas putih menandai satu temuan; bergeser halus saat temuan diganti, diam saat data sama.
  function tandai(t) {
    const alas = $(".papan .alas");
    if (!alas) return;
    const targetSig = t ? `${t.node}|${t.apd}|${t.peak_hour}` : "";
    if (targetSig === lastMarkSig && !alas.hidden === !!t) return;
    lastMarkSig = targetSig;

    root.querySelectorAll(".papan .temuan").forEach((el) => el.classList.remove("temuan"));
    if (!t) {
      alas.hidden = true;
      return;
    }
    const li = root.querySelector(`.papan .rak[data-l="${t.node}"] li[data-j="${t.peak_hour}"]`);
    const tum = li?.querySelector(`.tum[data-a="${t.apd}"]`);
    if (!li || !tum) {
      alas.hidden = true;
      return;
    }
    alas.hidden = false;
    li.classList.add("temuan");
    tum.classList.add("temuan");

    const p = $(".papan").getBoundingClientRect();
    const k = tum.getBoundingClientRect();
    const b = li.getBoundingClientRect();
    const x = t.apd === "helmet" ? li.querySelector(".jam").getBoundingClientRect().right : k.left - 8;
    const h = Math.min(b.height, Math.max(k.height + 12, 20));
    Object.assign(alas.style, {
      left: `${x - p.left}px`,
      top: `${b.bottom - h - p.top}px`,
      width: `${Math.max(12, k.right + 8 - x)}px`,
      height: `${h}px`,
    });
    requestAnimationFrame(() => requestAnimationFrame(() => alas.classList.add("jalan")));
  }

  function papan(d) {
    const list = d.findings || [];
    const t = list[pickIndex];
    if (!t) return;
    text($("h1"), t.heading);
    text($(".sub"), t.summary);

    const lihat = $(".papan .lihat");
    if (lihat) {
      lihat.hidden = false;
      text(lihat, `Lihat ${t.count} kejadian ini`);
      lihat.onclick = () => {
        const jamText = t.hour !== null ? `, jam ${t.hour} sampai ${t.hour + 1}` : "";
        openNotes({
          title: `Tanpa ${t.apd_label} ${t.where}${jamText}`,
          full: false,
          initWhere: t.node,
          initApd: t.apd,
          initHour: t.hour,
        });
      };
    }

    tandai(t);

    const nextBtn = $(".lain");
    nextBtn.hidden = list.length < 2;
    if (list.length >= 2) {
      const nextIdx = (pickIndex + 1) % list.length;
      const nx = list[nextIdx];
      text(nextBtn.querySelector("b"), `${nextIdx ? "Berikutnya: " : "Kembali: "}${nx.next_title}`);
      text(nextBtn.querySelector("small"), `${nx.count} kali. Temuan ke-${nextIdx + 1} dari ${list.length}`);
      nextBtn.onclick = () => {
        pickIndex = nextIdx;
        papan(d);
      };
    }
  }

  function tenang(d, title, sub, hasAny) {
    text($("h1"), title);
    text($(".sub"), sub);
    $(".lain").hidden = true;
    if (d.violations_total > 0) {
      rak(d);
      tandai(null);
      const lihat = $(".papan .lihat");
      if (lihat) lihat.hidden = true;
      return;
    }
    const sig = hasAny ? "EMPTY_OK" : "EMPTY_NONE";
    if (sig === lastShelfSig) return;
    lastShelfSig = sig;
    lastMarkSig = "";
    const board = $(".papan");
    if (hasAny) {
      const wrap = html(`<div class="lengkap"></div>`);
      wrap.append(apdNode("helmet"), apdNode("vest"));
      board.replaceChildren(wrap);
    } else {
      board.replaceChildren(html(`<p class="hampa">Belum ada catatan di rentang ini</p>`));
    }
  }

  function openDailyChart(d) {
    const days = d.daily_history || [];
    const body = document.createElement("div");
    if (!days.length) {
      const p = html(`<p class="ket"></p>`);
      text(p, "Belum ada catatan untuk digambar.");
      body.append(p);
      openDrawer(actions.host, { title: "Pelanggaran per hari", body });
      return;
    }

    const locTitle = where === "semua" ? "Semua lokasi" : (actions.nodes.find((n) => n.id === where)?.title || where);
    const hasGaps = days.some((x) => !x.has_data);
    const lead = html(`<p class="ket"></p>`);
    const spanStr = days.length === 1 ? days[0].short : `${days[0].short} sampai ${days[days.length - 1].short}`;
    text(
      lead,
      `${locTitle}, ${spanStr}. Batang gelap: rentang yang dipilih.${hasGaps ? " Hari bertanda – tidak ada catatan." : ""}`,
    );
    body.append(lead);

    const vals = days.filter((x) => x.has_data).map((x) => x.violations);
    const mx = vals.length ? Math.max(...vals) : 0;
    const step = mx > 12 ? 5 : 2;
    const top = Math.max(step, Math.ceil((mx + 1) / step) * step);
    const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);

    const chart = html(`<div class="batang" role="img"><div class="skala"></div><ol></ol></div>`);
    chart.setAttribute(
      "aria-label",
      days.map((x) => `${x.long}: ${x.has_data ? `${x.violations} pelanggaran` : "tidak ada catatan"}`).join(", "),
    );

    const skala = chart.querySelector(".skala");
    for (const g of ticks) {
      const tick = html(`<i><span></span></i>`);
      tick.style.setProperty("--y", String(g / top));
      text(tick.firstElementChild, String(g));
      skala.append(tick);
    }

    const ol = chart.querySelector("ol");
    for (const x of days) {
      const li = document.createElement("li");
      if (x.selected) li.classList.add("pilih");
      if (x.has_data) {
        const bar = html(`<i><b></b></i>`);
        bar.style.setProperty("--y", String(x.violations / top));
        text(bar.firstElementChild, String(x.violations));
        if (typeof x.compared === "number" && x.compared < x.violations) {
          bar.classList.add("sebagian"); // sisanya terjadi setelah jam ini, jadi tidak ikut dibandingkan
          bar.style.setProperty("--ikut", String(x.compared / x.violations));
        }
        li.append(bar);
      } else {
        li.classList.add("kosong");
        const mark = html(`<em class="tiada">–</em>`);
        mark.title = "Tidak ada catatan";
        li.append(mark);
      }
      const lbl = html(`<span><small></small></span>`);
      lbl.insertBefore(document.createTextNode(String(x.day)), lbl.firstChild);
      text(lbl.querySelector("small"), x.weekday);
      li.append(lbl);
      ol.append(li);
    }
    body.append(chart);

    const cmp = d.compare || {};
    if (d.daily_history?.at(-1)?.selected && cmp.prev_total !== null && cmp.prev_total !== undefined) {
      const foot = html(`<p class="ket"></p>`);
      const cut = days.find((x) => typeof x.compared === "number" && x.compared < x.violations);
      text(foot, `Hari ini belum selesai. Karena itu pembandingnya, ${cmp.prev_total} pelanggaran, juga dihitung sampai jam yang sama.${cut ? ` Bagian bergaris di tanggal ${cut.day} tidak ikut dihitung.` : ""}`);
      body.append(foot);
    }
    if (where !== "zoneA" && cmp.gate_total > 0) {
      const foot = html(`<p class="ket"></p>`);
      text(foot, `Orang yang lewat tidak sama banyak tiap hari. Di rentang ini gerbang memeriksa ${cmp.gate_total} kali.`);
      body.append(foot);
    }

    openDrawer(actions.host, { title: "Pelanggaran per hari", body });
  }

  function openNotes({ title, full, initWhere, initApd, initHour }) {
    let fPart = "";
    let fApd = initApd || "";
    const body = document.createElement("div");
    const jamjam = html(`<div class="jamjam" hidden></div>`);
    const partGroup = html(`<div class="saring" role="group" aria-label="Jam"></div>`);
    const apdGroup = html(`<div class="saring" role="group" aria-label="APD"></div>`);
    const noteCap = html(`<p class="catatan-batas" hidden></p>`);
    const listWrap = html(`<div class="t"></div>`);

    if (full) body.append(jamjam, partGroup, apdGroup);
    body.append(noteCap, listWrap);

    const footerCount = html(`<span class="jml"></span>`);
    const footerCsv = html(`<a class="tombol" download>Download CSV</a>`);

    const syncButtons = () => {
      sync(partGroup, PART_OPTIONS, () => html(`<button type="button"></button>`), (b, [k, lbl]) => {
        text(b, lbl);
        b.setAttribute("aria-pressed", String(fPart === k));
        b.onclick = () => { fPart = k; load(); };
      });
      sync(apdGroup, APD_OPTIONS, () => html(`<button type="button"></button>`), (b, [k, lbl]) => {
        text(b, lbl);
        b.setAttribute("aria-pressed", String(fApd === k));
        b.onclick = () => { fApd = k; load(); };
      });
    };

    let reqId = 0;
    async function load() {
      const id = ++reqId;
      if (full) syncButtons();
      const params = buildParams({
        where: initWhere,
        part: fPart,
        apd: fApd,
        hour: initHour,
      });
      footerCsv.href = `/iris/csv/pelanggaran?${params}`;
      const res = await fetch(`/iris/recap?${params}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
      if (id !== reqId || !res) return;

      if (full && res.hourly) renderJamJam(jamjam, res.hourly);

      const rows = res.violations || [];
      text(footerCount, `${res.violations_total} kejadian`);
      if (res.violations_total > rows.length) {
        noteCap.hidden = false;
        text(noteCap, `Menampilkan ${rows.length} terbaru dari ${res.violations_total} pelanggaran. Download CSV untuk semua data.`);
      } else {
        noteCap.hidden = true;
      }

      if (!rows.length) {
        listWrap.replaceChildren(html(`<p>Tidak ada kejadian.</p>`));
        return;
      }

      const tbl = html(`<table><tbody></tbody></table>`);
      const tb = tbl.querySelector("tbody");
      let lastDay = "";
      for (const r of rows) {
        if (r.day !== lastDay) {
          lastDay = r.day;
          const trDay = html(`<tr class="tgl"><td colspan="4"></td></tr>`);
          text(trDay.firstElementChild, r.day_label);
          tb.append(trDay);
        }
        const tr = html(`<tr><td></td><td></td><td></td><td></td></tr>`);
        text(tr.children[0], r.time);
        text(tr.children[1], r.node_title);
        text(tr.children[2], r.what);
        text(tr.children[3], r.kind);
        tb.append(tr);
      }
      listWrap.replaceChildren(tbl);
    }

    openDrawer(actions.host, { title, body, footer: [footerCount, footerCsv] });
    load();
  }
}

function jajar(jenis, n, s) {
  const w = s * LEBAR[jenis];
  const [vw, vh] = VB[jenis];
  const k = jenis === "helmet" ? (s * 1.04) / vw : (s * 0.9) / vh;
  const sil = jenis === "helmet" ? helmetSilhouettePath() : vestSilhouettePath();
  const h = s * 0.9;
  const parts = [];
  for (let i = 0; i < n; i++) {
    const tx = (i * w + (w - vw * k) / 2).toFixed(1);
    const ty = (h - vh * k).toFixed(1);
    parts.push(`<g transform="translate(${tx} ${ty}) scale(${k.toFixed(4)})">${sil}</g>`);
  }
  return html(`<svg width="${(n * w).toFixed(1)}" height="${h.toFixed(1)}" aria-hidden="true">${parts.join("")}</svg>`);
}

function renderJamJam(container, hourly) {
  const totals = hourly.totals || [];
  const labels = hourly.labels || [];
  const hasAny = totals.some((v) => v > 0);
  container.hidden = !hasAny;
  if (!hasAny) return;
  let first = totals.findIndex((v) => v > 0);
  let last = totals.length - 1;
  while (last > first && totals[last] === 0) last -= 1;
  const max = Math.max(1, ...totals);
  const frag = document.createDocumentFragment();
  for (let h = first; h <= last; h++) {
    const s1 = document.createElement("span");
    text(s1, `${labels[h]}.00`);
    const bar = document.createElement("i");
    bar.style.setProperty("--p", String(totals[h] / max));
    const s2 = document.createElement("span");
    text(s2, String(totals[h]));
    frag.append(s1, bar, s2);
  }
  container.replaceChildren(frag);
}
