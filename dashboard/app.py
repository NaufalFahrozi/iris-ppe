"""Dashboard IRIS (Streamlit): status node, hasil classifier, sensor fisik, grafik riwayat, dan event.

Jalankan dari root repo:
    .venv\\Scripts\\streamlit run dashboard/app.py               # data asli dari MQTT (HiveMQ)
    .venv\\Scripts\\streamlit run dashboard/app.py -- --sim      # mode simulasi, tanpa internet/ESP32/kamera
lalu buka http://localhost:8501. Sumber data juga bisa diganti dari sidebar.

Isi data: store.py (penampung + MQTT), sim.py (data contoh), charts.py (grafik Plotly).
Panel asisten LLM (opsional) nanti cukup memakai build_context() di bawah sebagai konteks, supaya jawabannya
hanya berdasar angka asli; API key disimpan di .env.
"""

import argparse
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import charts  # noqa: E402
from sim import Simulator  # noqa: E402
from store import EVENT_CSV, MqttSource, Store  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CLASSIFIER_DIR = ROOT / "docs" / "assets" / "classifier"  # keluaran training classifier (metrics.md, png)

NODES = ["gate1", "zoneA"]  # sama dengan firmware/src/config.h
NODE_TITLE = {"gate1": "Gerbang masuk", "zoneA": "Zona kerja A"}
BIN_S = 30           # lebar bin grafik (detik)
STALE_S = 15         # status node lebih tua dari ini dianggap offline
SENSOR_STALE_S = 10
HEARTBEAT_STALE_S = 5
MODES = {"live": "Live · MQTT", "sim": "Simulasi"}

STATE_VIEW = {  # state -> (kategori status, ikon, label Indonesia)
    "GRANTED": ("good", "✔", "Akses diberikan"),
    "NORMAL": ("good", "✔", "Zona aman"),
    "IDLE": ("neutral", "○", "Siap, menunggu orang"),
    "WARNING": ("warning", "⚠", "Peringatan"),
    "DENIED": ("critical", "✖", "Akses ditolak"),
    "ALARM": ("critical", "✖", "Alarm"),
    "FAULT": ("serious", "⏻", "Gangguan vision"),
    "OFFLINE": ("neutral", "–", "Node offline"),
}
EVENT_LABEL = {"granted": "Izin masuk", "denied": "Ditolak", "warning": "Peringatan", "alarm": "Alarm",
               "cleared": "Patuh kembali", "fault": "Gangguan", "recovered": "Pulih"}

st.set_page_config(page_title="IRIS Dashboard", page_icon="🦺", layout="wide")


# ---------- Sumber data (dibuat sekali per proses, dipakai bersama semua tab browser) ----------
@st.cache_resource
def live_source():
    store = Store(log_csv=True)
    return store, MqttSource(store)


@st.cache_resource
def sim_source():
    store = Store(log_csv=False)  # data contoh tidak dicampur ke events.csv
    return store, Simulator(store)


def default_mode():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true")
    args, _ = ap.parse_known_args(sys.argv[1:])
    return "sim" if args.sim else "live"


# ---------- Gaya ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root { --good:#0ca30c; --warning:#fab219; --serious:#ec835a; --critical:#d03b3b; --neutral:#898781;
        --ink:#0b0b0b; --ink2:#52514e; --muted:#898781; --surface:#fcfcfb; --page:#f4f4f1; --border:rgba(11,11,11,.10); }
html, body, [class*="css"] { font-family: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif; }
.block-container { padding-top: 2.6rem; padding-bottom: 2rem; max-width: 1400px; }
.iris-head { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:6px; }
.iris-brand { display:flex; align-items:baseline; gap:12px; }
.iris-brand .logo { font-size:34px; font-weight:700; letter-spacing:.08em; color:var(--ink); line-height:1.1; }
.iris-brand span { color:var(--ink2); font-size:14px; }
.pills { display:flex; gap:8px; flex-wrap:wrap; }
.pill { padding:4px 11px; border-radius:999px; font-size:13px; border:1px solid var(--border); background:var(--surface); white-space:nowrap; }
.pill-good { color:#006300; } .pill-critical { color:var(--critical); } .pill-serious { color:#a8461f; }
.pill-sim { color:#1d5fae; background:#eaf2fc; border-color:#c4dbf5; }
.state { display:flex; align-items:baseline; gap:10px; padding:12px 14px; border-radius:10px;
         border-left:7px solid var(--neutral); background:var(--page); margin:2px 0 10px; }
.state .ic { font-size:22px; } .state .code { font-size:22px; font-weight:700; letter-spacing:.02em; }
.state .lb { color:var(--ink2); font-size:14px; }
.state-good { border-left-color:var(--good);} .state-good .ic { color:var(--good);}
.state-warning { border-left-color:var(--warning);} .state-warning .ic { color:#9a6a00;}
.state-critical { border-left-color:var(--critical); background:#fbeeee;} .state-critical .ic { color:var(--critical);}
.state-serious { border-left-color:var(--serious);} .state-serious .ic { color:#a8461f;}
.pred { display:flex; align-items:center; gap:12px; padding:10px 14px; border:1px solid var(--border); border-radius:10px; background:var(--surface); margin-bottom:10px; }
.pred .tag { font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.06em; }
.pred .cls { font-size:20px; font-weight:700; }
.pred .dot { width:14px; height:14px; border-radius:50%; flex:none; }
.pred .bar { flex:1; height:8px; background:#e9e8e3; border-radius:99px; overflow:hidden; min-width:60px; }
.pred .bar > div { height:100%; border-radius:99px; }
.pred .pct { font-variant-numeric: tabular-nums; color:var(--ink2); font-size:14px; min-width:44px; text-align:right; }
.sensors { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:8px; margin-bottom:10px; }
.sensor { border:1px solid var(--border); border-radius:10px; padding:8px 10px; background:var(--surface); }
.sensor .k { font-size:12px; color:var(--muted); } .sensor .v { font-size:19px; font-weight:600; font-variant-numeric: tabular-nums; }
.sensor .v small { font-size:12px; color:var(--muted); font-weight:500; }
.kv { width:100%; border-collapse:collapse; font-size:14px; } .kv td { padding:3px 0; border:none; } .kv td.k { color:var(--muted); width:46%; }
.caption { color:var(--muted); font-size:13px; margin:-4px 0 4px; }
div[data-testid="stMetric"] { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:12px 16px; }
div[data-testid="stMetricValue"] { font-weight:700; }
</style>
""", unsafe_allow_html=True)


# ---------- Komponen HTML kecil ----------
def pill(text, kind):
    return f'<span class="pill pill-{kind}">{escape(text)}</span>'


def state_html(state):
    kind, icon, label = STATE_VIEW.get(state, ("neutral", "?", state))
    return (f'<div class="state state-{kind}"><span class="ic">{icon}</span><span class="code">{escape(state)}</span>'
            f'<span class="lb">{escape(label)}</span></div>')


def prediction_html(pred, now):
    if not pred or now - pred["_rx"] > STALE_S:
        return ('<div class="pred"><div><div class="tag">Prediksi model</div>'
                '<div class="cls" style="color:var(--muted)">belum ada</div></div></div>')
    label, kind = charts.class_view(pred["cls"])
    conf = pred.get("conf")
    color = charts.STATUS[kind]
    bar = (f'<div class="bar"><div style="width:{conf * 100:.0f}%;background:{color}"></div></div>'
           f'<span class="pct">{conf * 100:.0f}%</span>') if conf is not None else ""
    model = escape(str(pred.get("model", "")))
    return (f'<div class="pred"><span class="dot" style="background:{color}"></span>'
            f'<div><div class="tag">Prediksi model{" · " + model if model else ""}</div>'
            f'<div class="cls">{escape(label)}</div></div>{bar}</div>')


def sensors_html(values, now):
    if not values or now - values["_rx"] > SENSOR_STALE_S:
        return '<p class="caption">Sensor fisik belum mengirim data.</p>'
    cells = []
    for key, (label, unit) in charts.SENSOR_VIEW.items():
        if key not in values:
            continue
        v = values[key]
        if key in ("pir", "ir"):
            text = "ada" if v else "tidak"
        elif key == "ldr":
            text = f"{v:.0f}"
        else:
            text = f"{v:.1f}<small> {unit}</small>"
        cells.append(f'<div class="sensor"><div class="k">{escape(label)}</div><div class="v">{text}</div></div>')
    return f'<div class="sensors">{"".join(cells)}</div>'


def details_html(s, age):
    missing = ", ".join(charts.ITEM_LABEL.get(m, m) for m in s.get("missing", [])) or "–"
    rows = [("Mode", f"{s.get('mode', '-')} · sumber {s.get('source', '-')}"
                     + (f" · kendali {s['driver']}" if s.get("driver") else "")),
            ("Palang", "terbuka" if s.get("gate") == "open" else "tertutup") if s.get("mode") == "gate" else
            ("Durasi pelanggaran", f"{s.get('violation_s', 0)} s"),
            ("Orang terdeteksi", str(s.get("person_count", "-"))),
            ("APD kurang", missing),
            ("Update terakhir", f"{age:.0f} s lalu" if age < 3600 else "data lama (retained)")]
    return '<table class="kv">' + "".join(f'<tr><td class="k">{escape(k)}</td><td>{escape(v)}</td></tr>'
                                          for k, v in rows) + "</table>"


def build_context(snap, now):
    """Ringkasan data asli untuk panel asisten LLM nanti (LLM tidak boleh mengarang angka di luar ini)."""
    lines = []
    for node in NODES:
        s = snap["nodes"].get(node, {})
        p = snap["latest_prediction"].get(node, {})
        v = {k: x for k, x in snap["latest_sensors"].get(node, {}).items() if k != "_rx"}
        lines.append(f"{node}: state={s.get('state', 'OFFLINE')} missing={s.get('missing', [])} "
                     f"orang={s.get('person_count', 0)} prediksi={p.get('cls')} conf={p.get('conf')} sensor={v}")
    events = snap["events"][-10:]
    lines += [f"event {datetime.fromtimestamp(e['_rx']):%H:%M:%S} {e['node']} {e.get('type')} {e.get('missing', [])}"
              for e in events]
    return "\n".join(lines)


# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### Sumber data")
    if "mode" not in st.session_state:
        st.session_state.mode = default_mode()
    st.radio("Sumber data", list(MODES), format_func=MODES.get, key="mode", label_visibility="collapsed")
    st.caption("**Live**: data asli dari ESP32, server vision, dan classifier lewat broker HiveMQ.  \n"
               "**Simulasi**: data contoh di laptop ini, tanpa internet, ESP32, atau kamera.")
    window_min = st.select_slider("Rentang grafik", options=[2, 5, 10, 30], value=5, format_func=lambda m: f"{m} menit")
    st.divider()
    st.caption("IRIS · Smart PPE Compliance Gate & Monitoring  \nTim Montblanc · Universitas Mulawarman  \n"
               "Samsung Innovation Campus Batch 8")

mode = st.session_state.mode
store, source = sim_source() if mode == "sim" else live_source()
WINDOW_S = window_min * 60


# ---------- Bagian live (digambar ulang tiap detik) ----------
@st.fragment(run_every=1.0)
def live_view():
    snap, now = store.snapshot(), time.time()
    hb = snap["heartbeat"]
    vision_on = hb is not None and now - hb["_rx"] <= HEARTBEAT_STALE_S

    if mode == "sim":
        pills = [pill("◉ Mode simulasi", "sim")]
    else:
        pills = [pill("✔ Broker terhubung" if source.connected else "✖ Broker terputus",
                      "good" if source.connected else "critical")]
    pills.append(pill("✔ Server vision online" if vision_on else "⏻ Server vision offline",
                      "good" if vision_on else "serious"))
    st.markdown(f'<div class="iris-head"><div class="iris-brand"><span class="logo">IRIS</span>'
                f'<span>Dashboard Kepatuhan APD · Tim Montblanc</span></div>'
                f'<div class="pills">{"".join(pills)}</div></div>', unsafe_allow_html=True)

    if mode == "live" and not source.connected and now - snap["started"] > 10:
        st.warning("Belum tersambung ke broker MQTT. Cek internet, atau pilih **Simulasi** di sidebar untuk demo "
                   "tanpa internet." + (f" (galat: {source.error})" if source.error else ""), icon="📡")

    # ---- KPI ----
    det = [d for d in snap["detections"] if d[0] >= snap["started"]]
    persons, compliant = sum(d[2] for d in det), sum(d[3] for d in det)
    events = snap["events"]
    count = lambda *types: sum(1 for e in events if e.get("type") in types)  # noqa: E731
    k = st.columns(4)
    k[0].metric("Compliance rate sesi", f"{100 * compliant / persons:.0f}%" if persons else "–",
                help="Persentase deteksi orang yang memakai helm dan rompi sejak dashboard dibuka")
    k[1].metric("Pelanggaran", count("denied", "alarm"), help="Event ditolak (gerbang) + alarm (zona)")
    k[2].metric("Izin masuk", count("granted"), help="Berapa kali palang dibuka")
    k[3].metric("Server vision", f"{hb.get('fps', 0):.1f} FPS" if vision_on else "offline",
                help="Dari heartbeat server vision (1 Hz)")

    # ---- Kartu node ----
    cols = st.columns(len(NODES), gap="medium")
    for col, node in zip(cols, NODES):
        with col, st.container(border=True):
            s = snap["nodes"].get(node) or {"state": "OFFLINE", "_rx": 0}
            age = now - s["_rx"]
            state = s.get("state", "OFFLINE") if age <= STALE_S else "OFFLINE"
            head, btn = st.columns([3, 1], vertical_alignment="center")
            head.markdown(f"**{NODE_TITLE.get(node, node)}** &nbsp;<span style='color:var(--muted)'>`{node}`</span>",
                          unsafe_allow_html=True)
            if btn.button("Reset alarm", key=f"reset-{node}", width="stretch",
                          help="Kirim perintah reset (override) ke ESP32"):
                ok = source.send_reset(node)
                st.toast(f"Reset dikirim ke {node}" if ok else "Gagal: broker belum tersambung",
                         icon="✅" if ok else "⚠️")
            st.markdown(state_html(state), unsafe_allow_html=True)
            st.markdown(prediction_html(snap["latest_prediction"].get(node), now), unsafe_allow_html=True)
            st.markdown(sensors_html(snap["latest_sensors"].get(node), now), unsafe_allow_html=True)
            if "mode" in s:
                st.markdown(details_html(s, age), unsafe_allow_html=True)
            else:  # belum ada status, atau pesan Last Will "OFFLINE"
                st.caption("Belum ada status dari node ini sejak dashboard dibuka.")

    # ---- Grafik riwayat ----
    cfg = {"displayModeBar": False}
    tabs = st.tabs(["Kepatuhan", "Pelanggaran", "Prediksi model", "Sensor fisik"])
    with tabs[0]:
        st.markdown(f'<p class="caption">Persentase orang terdeteksi yang memakai helm dan rompi, per {BIN_S} detik</p>',
                    unsafe_allow_html=True)
        st.plotly_chart(charts.compliance_figure(snap["detections"], now, WINDOW_S, BIN_S), config=cfg, theme=None,
                        key="g-compliance", width="stretch")
    with tabs[1]:
        st.markdown(f'<p class="caption">Event ditolak/alarm menurut APD yang kurang, per {BIN_S} detik</p>',
                    unsafe_allow_html=True)
        st.plotly_chart(charts.violations_figure(events, now, WINDOW_S, BIN_S), config=cfg, theme=None,
                        key="g-violations", width="stretch")
    with tabs[2]:
        left, right = st.columns([3, 1.2])
        with left:
            st.markdown('<p class="caption">Kelas hasil classifier per node dari waktu ke waktu</p>',
                        unsafe_allow_html=True)
            st.plotly_chart(charts.prediction_figure(snap["predictions"], now, WINDOW_S, NODES), config=cfg, theme=None,
                            key="g-pred", width="stretch")
        with right:
            node = st.selectbox("Peluang tiap kelas", NODES, format_func=lambda n: NODE_TITLE.get(n, n),
                                key="probs-node")
            p = snap["latest_prediction"].get(node)
            if p and isinstance(p.get("probs"), dict) and p["probs"]:
                st.plotly_chart(charts.probs_figure(p["probs"]), config=cfg, theme=None, key="g-probs",
                                width="stretch")
            else:
                st.caption("Classifier belum mengirim peluang per kelas (`probs`).")
    with tabs[3]:
        st.markdown('<p class="caption">Sensor fisik ESP32 (DHT11 dan LDR), satu garis per node</p>',
                    unsafe_allow_html=True)
        st.plotly_chart(charts.sensors_figure(snap["sensors"], now, WINDOW_S, NODES), config=cfg, theme=None,
                        key="g-sensors", width="stretch")

    # ---- Event terbaru ----
    st.markdown("#### Event terbaru")
    if events:
        df = pd.DataFrame([{
            "Waktu": datetime.fromtimestamp(e["_rx"]).strftime("%H:%M:%S"),
            "Node": e["node"],
            "Kejadian": EVENT_LABEL.get(e.get("type"), e.get("type")),
            "APD kurang": ", ".join(charts.ITEM_LABEL.get(m, m) for m in e.get("missing", [])) or "–",
            "Orang": e.get("person_count", "–"),
            "Durasi (s)": e.get("duration_s", "–"),
        } for e in reversed(events[-15:])])
        st.dataframe(df, hide_index=True, width="stretch", height=min(38 + 35 * len(df), 400))
    else:
        st.caption("Belum ada event.")


live_view()

# ---------- Bagian statis ----------
c1, c2 = st.columns(2)
with c1:
    if mode == "live" and EVENT_CSV.exists():
        st.download_button("⬇ Unduh log event (CSV)", EVENT_CSV.read_bytes(), file_name="iris-events.csv",
                           mime="text/csv")
with c2:
    metrics_md = CLASSIFIER_DIR / "metrics.md"
    if metrics_md.exists():
        with st.expander("Evaluasi model classifier"):
            st.markdown(metrics_md.read_text(encoding="utf-8"))
            for img in ("confusion_matrix.png", "feature_importance.png"):
                if (CLASSIFIER_DIR / img).exists():
                    st.image(str(CLASSIFIER_DIR / img))
