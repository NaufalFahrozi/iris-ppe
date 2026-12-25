"""Dashboard IRIS (Streamlit): alur keputusan langsung, riwayat, rekap untuk pengawas K3, dan evaluasi model.

Jalankan dari root repo:
    .venv\\Scripts\\python -m streamlit run dashboard/app.py               # data asli dari MQTT (HiveMQ)
    .venv\\Scripts\\python -m streamlit run dashboard/app.py -- --sim      # mode simulasi, tanpa internet/ESP32/kamera
lalu buka http://localhost:8501. Sumber data juga bisa diganti dari panel kiri.

    -- --nodes gate1            hanya tampilkan node tertentu
    -- --preview-port 8765      port pratinjau kamera dari `run_vision.py --preview-port` (bawaan 8765,8766; 0 = mati)

Isi: store.py (penampung + MQTT), sim.py (data contoh), view.py (kalimat dan status tampilan langsung),
live/ (gambar tampilan langsung), history.py (rekap), charts.py (grafik Plotly), rules.py (batas waktu firmware).
"""

import argparse
import base64
import re
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from store import EVENT_CSV, HISTORY_S, MqttSource, Store  # noqa: E402  (menambahkan vision/ ke sys.path)

import charts  # noqa: E402
import history  # noqa: E402
import view  # noqa: E402
from rules import EVENT_LABEL, ZONE_WARN_S, missing_text  # noqa: E402
from sim import SCENES, Simulator  # noqa: E402

CLASSIFIER_DIR = HERE.parent / "docs" / "assets" / "classifier"  # keluaran training classifier (metrics.md, png)
ALL_NODES = ["gate1", "zoneA"]  # sama dengan firmware/src/config.h
NODE_TITLE = {"gate1": "Gerbang masuk", "zoneA": "Zona kerja A"}
PAGES = {"riwayat": "Riwayat", "rekap": "Rekap K3", "model": "Model"}
MODES = {"live": "Live (MQTT)", "sim": "Simulasi"}
LIVE_REFRESH_S, PAGE_REFRESH_S = 0.5, 2.0


def options():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--nodes", default=",".join(ALL_NODES))
    ap.add_argument("--preview-port", default="8765,8766")
    args, _ = ap.parse_known_args(sys.argv[1:])
    args.nodes = [n for n in args.nodes.split(",") if n in ALL_NODES] or ALL_NODES
    args.preview_port = [int(p) for p in args.preview_port.split(",") if p.strip().isdigit() and int(p)]
    return args


OPT = options()
# Dibuka dari HP atau laptop lain (server dijalankan dengan --server.address 0.0.0.0): cuma boleh melihat
READ_ONLY = st.context.ip_address is not None
NODES = OPT.nodes

st.set_page_config(page_title="IRIS Dashboard", page_icon=str(HERE / "static" / "favicon.png"), layout="wide",
                   initial_sidebar_state="collapsed")


# ---------- Sumber data (dibuat sekali per proses, dipakai bersama semua tab browser) ----------
@st.cache_resource
def live_source():
    store = Store(log_csv=True)
    return store, MqttSource(store)


@st.cache_resource
def sim_source():
    # data contoh tidak dicampur ke events.csv; riwayat 30 menit pertama dibuat langsung oleh Simulator
    store = Store(log_csv=False, started=time.time() - HISTORY_S)
    return store, Simulator(store)


# ---------- Gaya dan komponen tampilan langsung ----------
def load_css(path: Path) -> str:
    """Ganti satuan `20u` menjadi calc(20 * var(--u)); lihat catatan di live/live.css."""
    return re.sub(r"(?<![\w#.-])(-?\d*\.?\d+)u\b", r"calc(\1 * var(--u))", path.read_text(encoding="utf-8"))


live_component = st.components.v2.component(
    "iris_live", html=(HERE / "live" / "live.html").read_text(encoding="utf-8"),
    css=load_css(HERE / "live" / "live.css"), js=(HERE / "live" / "live.js").read_text(encoding="utf-8"))

st.html(f"<style>{load_css(HERE / 'app.css')}</style>")
LOGO = "data:image/png;base64," + base64.b64encode((HERE / "static" / "iris-logo.png").read_bytes()).decode()

# ---------- Panel kiri ----------
with st.sidebar:
    if "mode" not in st.session_state:
        st.session_state.mode = "sim" if OPT.sim else "live"
    st.radio("Sumber data", list(MODES), format_func=MODES.get, key="mode", disabled=READ_ONLY)
    st.caption("**Live**: data asli dari ESP32, server vision, dan classifier lewat broker MQTT.  \n"
               "**Simulasi**: data contoh di laptop ini, tanpa internet, ESP32, atau kamera.")
    mode = st.session_state.mode
    store, source = sim_source() if mode == "sim" else live_source()
    if mode == "sim" and not READ_ONLY:  # adegan berlaku untuk semua layar, jadi hanya laptop yang memilih
        scene = st.selectbox("Keadaan simulasi", list(SCENES), format_func=lambda s: SCENES[s][0], key="adegan",
                             bind="query-params", help="Tahan satu keadaan untuk latihan demo. Berlaku untuk semua node.")
        source.scene = scene
    st.divider()
    st.caption("IRIS: Smart PPE Compliance Gate and Monitoring System  \nTim Montblanc, Universitas Mulawarman  \n"
               "Samsung Innovation Campus Batch 8")

# ---------- Baris atas ----------
def chip(text, kind, title=""):
    return f'<span class="chip {kind}" title="{escape(title)}">{escape(text)}</span>'


def chips_html(snap, now, node=None):
    out = []
    if mode == "sim" or any(view.is_sim(snap, n) for n in NODES):
        out.append(chip("SIMULASI, data contoh", "sim"))
    if mode == "live":
        if source.connected:
            out.append(chip("Broker terhubung", "ok", "Tersambung ke broker MQTT"))
        elif now - snap["started"] > 10:
            out.append(chip("Broker terputus, cek internet", "bad", source.error or ""))
        else:
            out.append(chip("Menyambung ke broker", ""))
    out.append(chip(*view.vision_chip(snap, node, now)))
    if store.log_error:
        out.append(chip("events.csv tidak bisa ditulis", "bad", store.log_error))
    return f'<div class="chips">{"".join(out)}<span class="clock">{datetime.now():%H.%M.%S}</span></div>'


def touched():
    st.session_state.nav_touched = True


if "goto" in st.session_state:  # dipasang live_view() di bawah; harus sebelum widget dibuat
    st.session_state.halaman = st.session_state.pop("goto")
elif st.query_params.get("halaman"):
    st.session_state.setdefault("nav_touched", True)

with st.container(horizontal=True, key="topbar", vertical_alignment="center"):
    st.html(f'<img class="logo" src="{LOGO}" alt="IRIS">', width="content")
    page = st.segmented_control("Halaman", [*NODES, *PAGES], format_func=lambda p: NODE_TITLE.get(p) or PAGES[p],
                                default=NODES[0], key="halaman", bind="query-params", label_visibility="collapsed",
                                required=True, on_change=touched)
    chips_slot = st.container(width="stretch")


# ---------- Tampilan langsung ----------
@st.fragment(run_every=LIVE_REFRESH_S)
def live_view(node):
    snap, now = store.latest(), time.time()
    # Belum memilih halaman: ikuti node yang hidup, mis. launcher menjalankan mode zona
    if not st.session_state.get("nav_touched") and view.node_state(snap, node, now) in (None, "OFFLINE"):
        alive = [n for n in NODES if view.node_state(snap, n, now) not in (None, "OFFLINE")]
        if alive:
            st.session_state.goto = alive[0]
            st.rerun()
    with chips_slot:
        st.html(chips_html(snap, now, node))
    data = view.build(snap, node, now, preview_ports=[] if mode == "sim" else OPT.preview_port,
                      metrics=view.load_metrics())
    data["sim"] = data["sim"] or mode == "sim"
    data["read_only"] = READ_ONLY
    others = [n for n in NODES if n != node]
    data["other"] = {"title": NODE_TITLE[others[0]], **view.summary(snap, others[0], now)} if others else None
    result = live_component(data=data, key="live", on_reset_change=lambda: None)
    if result.reset in NODES and not READ_ONLY:
        ok = source.send_reset(result.reset)
        after = "Alarm zona berakhir setelah APD dipakai lagi." if result.reset.startswith("zone") else \
            "Palang tetap menunggu APD lengkap."
        st.toast(f"Perintah diam terkirim ke buzzer. {after}"
                 if ok else "Reset gagal dikirim: broker belum tersambung.")


# ---------- Riwayat sesi (memori, 30 menit) ----------
def figures(items):
    return '<div class="figs">' + "".join(
        f'<div><b class="{"none" if v is None else ""}">{escape("belum ada data" if v is None else str(v))}</b>'
        f'<span>{escape(k)}</span></div>' for k, v in items) + "</div>"


def chart(fig, key):
    st.plotly_chart(fig, config={"displayModeBar": False}, theme=None, key=key, width="stretch")


def event_table(rows, height):
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, width="stretch", height="content" if len(df) < 7 else height)


@st.fragment(run_every=PAGE_REFRESH_S)
def session_view():
    snap, now = store.snapshot(), time.time()
    with chips_slot:
        st.html(chips_html(snap, now))
    totals = [snap["totals"].get(n, {}) for n in NODES]
    total = lambda *names: sum(t.get(n, 0) for t in totals for n in names)  # noqa: E731
    persons = total("persons")
    head, pick = st.columns([3, 1.1], vertical_alignment="bottom")
    with pick:
        minutes = st.segmented_control("Rentang grafik", [2, 5, 10, 30], default=5, key="rentang", required=True,
                                       format_func=lambda m: f"{m} menit")
    with head:
        st.html(figures([
            ("deteksi patuh", f"{100 * total('compliant') / persons:.0f}%" if persons else None),
            ("pelanggaran (ditolak + alarm)", total("denied", "alarm")), ("izin masuk", total("granted")),
            ("sejak pukul", f"{datetime.fromtimestamp(snap['started']):%H.%M}")]))
    window, bin_s = minutes * 60, 30 if minutes <= 10 else 60
    nodes, dets = set(NODES), [d for d in snap["detections"] if d[1] in NODES]
    events = [e for e in snap["events"] if e["node"] in nodes]
    a, b = st.columns(2, gap="small")
    with a, st.container(key="panel-patuh"):
        st.markdown("### Orang yang memakai helm dan rompi")
        st.caption(f"Porsi deteksi orang yang APD-nya lengkap, per {bin_s} detik")
        chart(charts.compliance_figure(dets, now, window, bin_s, 270), "g-compliance")
    with b, st.container(key="panel-langgar"):
        st.markdown("### Pelanggaran")
        st.caption(f"Event ditolak dan alarm menurut APD yang kurang, per {bin_s} detik")
        chart(charts.violations_figure(events, now, window, bin_s, 270), "g-violations")
    a, b = st.columns(2, gap="small")
    with a, st.container(key="panel-kelas"):
        st.markdown("### Kelas dari model")
        st.caption("Hasil classifier per node dari waktu ke waktu")
        st.html(charts.class_legend())
        chart(charts.prediction_figure(snap["predictions"], now, window, NODES, NODE_TITLE, 232), "g-pred")
    with b, st.container(key="panel-cahaya"):
        st.markdown("### Cahaya di gambar kamera")
        st.caption("Diukur dari gambarnya sendiri. Kalau terlalu gelap, tebakan model kurang bisa dipercaya")
        chart(charts.brightness_figure(snap["brightness"], now, window, NODES, NODE_TITLE, 270), "g-light")
    with st.container(key="panel-event"):
        st.markdown("### Event terbaru")
        if events:
            event_table([{
                "Waktu": f"{datetime.fromtimestamp(e['_rx']):%H.%M.%S}", "Node": NODE_TITLE.get(e["node"], e["node"]),
                "Kejadian": EVENT_LABEL.get(e.get("type"), e.get("type")),
                "APD kurang": missing_text(e.get("missing")) or "–", "Orang": e.get("person_count"),
                "Durasi (detik)": e.get("duration_s"),
            } for e in reversed(events[-15:])], 320)
        else:
            st.caption("Belum ada event.")


# ---------- Rekap untuk pengawas K3 (log event, lintas hari) ----------
RANGES = {"Hari ini": 1, "7 hari": 7, "30 hari": 30, "Semua": None}


@st.fragment(run_every=PAGE_REFRESH_S)
def recap_view():
    snap, now = store.latest(), pd.Timestamp.now()
    with chips_slot:
        st.html(chips_html(snap, time.time()))
    raw = history.from_events(store.snapshot()["events"]) if mode == "sim" else history.load_csv(EVENT_CSV)
    c1, c2, c3, c4 = st.columns([1.5, 1.5, 0.9, 0.9], vertical_alignment="bottom")
    span = c1.segmented_control("Rentang", list(RANGES), default="30 hari", key="rekap-rentang", required=True)
    where = c2.segmented_control("Lokasi", ["Semua", *NODES], default="Semua", key="rekap-node", required=True,
                                 format_func=lambda n: NODE_TITLE.get(n, n))
    df = history.select(raw[raw["node"].isin(NODES)], RANGES[span], None if where == "Semua" else where, now)
    hours = history.per_hour(df)
    episodes, cut = history.zone_episodes(df)
    stamp = f"{now:%Y%m%d}" + ("-simulasi" if mode == "sim" else "")
    c3.download_button("Unduh event (CSV)", df.to_csv(index=False).encode("utf-8"), f"iris-event-{stamp}.csv",
                       "text/csv", disabled=df.empty, width="stretch", on_click="ignore")
    c4.download_button("Unduh rekap jam (CSV)", hours.assign(Total=hours.sum(axis=1)).to_csv().encode("utf-8"),
                       f"iris-rekap-jam-{stamp}.csv", "text/csv", disabled=df.empty, width="stretch", on_click="ignore")

    per = hours.sum(axis=1)
    kinds = hours.sum()
    busiest = f"{per.idxmax():02d}.00–{per.idxmax():02d}.59" if per.sum() else None
    st.html(figures([
        ("pelanggaran", int(per.sum()) if len(df) else None),
        ("paling sering kurang", kinds.idxmax() if kinds.sum() else None), ("jam paling rawan", busiest),
        ("median lama pelanggaran zona", f"{episodes['seconds'].median():.0f} detik" if len(episodes) else None),
        ("terlama", f"{episodes['seconds'].max():.0f} detik" if len(episodes) else None)]))
    a, b = st.columns([1.5, 1], gap="small")
    with a, st.container(key="panel-jam"):
        st.markdown("### Pelanggaran per jam")
        st.caption("Ditolak di gerbang dan alarm di zona, dijumlahkan menurut jam kejadian")
        chart(charts.per_hour_figure(hours, 400), "g-hour")
    with b, st.container(key="panel-lama"):
        st.markdown("### Lama pelanggaran di zona")
        st.caption(f"Dari APD lepas sampai patuh lagi, mulai {ZONE_WARN_S:.0f} detik"
                   + (f". {cut} terputus gangguan, tidak dihitung" if cut else ""),
                   help="Gerbang tidak ikut: ESP32 tidak mencatat kapan orang yang ditolak pergi.")
        chart(charts.durations_figure(history.duration_counts(episodes), 400), "g-dur")
    with st.container(key="panel-log"):
        st.markdown("### Log event")
        if len(df):
            shown = df.iloc[::-1].head(500)
            st.caption(f"{len(shown)} terbaru dari {len(df)} event. Semua event di rentang ini ikut di CSV.")
            event_table({
                "Waktu": shown["time"].dt.strftime("%d-%m-%Y %H.%M.%S"), "Lokasi": shown["node"].map(NODE_TITLE),
                "Kejadian": shown["type"].map(EVENT_LABEL).fillna(shown["type"]),
                "APD kurang": shown["missing"].map(history.KINDS).fillna("–"), "Orang": shown["person_count"],
                "Durasi (detik)": shown["duration_s"]}, 340)
        else:
            st.caption("Belum ada event di rentang ini.")


# ---------- Evaluasi model (berkas hasil training) ----------
def fixed(x):
    return f"{x:.3f}".replace(".", ",") if isinstance(x, (int, float)) else "–"


def table_html(head, rows):
    th = "".join(f"<th>{escape(h)}</th>" for h in head)
    return f'<table class="metrics"><tr>{th}</tr>' + "".join(
        f'<tr class="{"used" if "(dipakai)" in r[0] else ""}">' + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        for r in rows) + "</table>"


@st.fragment(run_every=PAGE_REFRESH_S)
def model_chips():
    with chips_slot:
        st.html(chips_html(store.latest(), time.time()))


def model_view():
    model_chips()
    m = view.load_metrics()
    name = m.get("selected_model")
    chosen, rule = (m.get("models") or {}).get(name) or {}, m.get("rule_baseline") or {}
    report = chosen.get("report") or {}
    classes = [c for c in charts.CLASS_ORDER if c in report]
    if not classes:
        st.markdown("## Belum ada hasil evaluasi")
        st.caption("Jalankan training/train_classifier.py, hasilnya muncul di sini.")
    else:
        cols = [("accuracy", "Akurasi"), ("precision_macro", "Precision"), ("recall_macro", "Recall"),
                ("f1_macro", "F1")]
        rows_n = m.get("rows") or {}
        a, b = st.columns([1.15, 1], gap="small")
        with a:
            with st.container(key="panel-banding"):
                st.markdown(f"### {view.MODEL_LABEL.get(name, name)} dan pembandingnya")
                made = str(m.get("generated_at", ""))[:10]
                st.caption(f"Hasil training {made}, bukan data simulasi. Diuji pada {rows_n.get('test', '–')} baris yang "
                           "tidak dipakai melatih.")
                rows = [[escape(view.MODEL_LABEL.get(k, k)) + (" (dipakai)" if k == name else "")]
                        + [fixed(v.get(c)) for c, _ in cols] for k, v in m["models"].items()]
                if rule:
                    rows.append(["Aturan geometri Stage 2"] + [fixed(rule.get(c)) for c, _ in cols])
                st.html(table_html(["", *(t for _, t in cols)], rows))
                if rule and isinstance(rule.get("f1_macro"), float) and rule["f1_macro"] > chosen.get("f1_macro", 0):
                    st.caption("Di data uji ini aturan geometri masih sedikit lebih baik daripada model.")
            with st.container(key="panel-kelas-f1"):
                st.markdown("### Per kelas")
                low = min(classes, key=lambda c: report[c]["recall"])
                st.caption(f"Paling sering salah dikenali: {charts.class_view(low)[0].replace('T', 't', 1)}")
                st.html(table_html(["", "Precision", "Recall", "F1", "Baris uji"], [
                    [charts.class_view(c)[0], fixed(report[c]["precision"]),
                     f'<span class="{"low" if c == low else ""}">{fixed(report[c]["recall"])}</span>',
                     fixed(report[c]["f1-score"]), f"{report[c]['support']:.0f}"] for c in classes]))
        with b:
            with st.container(key="panel-cm"):
                st.markdown("### Tebakan dibanding kenyataan")
                st.caption("Jumlah baris data uji. Kotak diagonal berarti tebakan benar")
                if len(chosen.get("confusion_matrix") or []) == len(classes):
                    chart(charts.confusion_figure(chosen["confusion_matrix"], classes, 430), "g-cm")
                else:
                    st.caption("Confusion matrix tidak ada di metrics.json.")
            light = m.get("accuracy_by_brightness") or []
            if light:
                with st.container(key="panel-redup"):
                    st.markdown("### Akurasi menurut cahaya")
                    st.html(table_html(["Cahaya gambar", "Rentang", "Model", "Aturan"], [
                        [escape(str(g.get("group", "–")).capitalize()),
                         f"{g.get('min', 0) * 100:.0f}–{g.get('max', 0) * 100:.0f}%", fixed(g.get("accuracy")),
                         fixed(g.get("rule_accuracy"))] for g in light]))
    metrics_md = CLASSIFIER_DIR / "metrics.md"
    if metrics_md.exists():
        with st.container(key="panel-md"), st.expander("Laporan evaluasi lengkap"):
            st.markdown(re.sub(r"!\[.*?\]\(.*?\)", "", metrics_md.read_text(encoding="utf-8")))
            for img in ("confusion_matrix.png", "feature_importance.png"):
                if (CLASSIFIER_DIR / img).exists():
                    st.image(str(CLASSIFIER_DIR / img))


if page in PAGES:
    with st.container(key="page"):
        {"riwayat": session_view, "rekap": recap_view, "model": model_view}[page]()
else:
    live_view(page or NODES[0])
