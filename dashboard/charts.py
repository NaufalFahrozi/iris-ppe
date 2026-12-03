"""Grafik Plotly dashboard IRIS (dipakai app.py lewat st.plotly_chart).

Warna dari palet referensi dataviz yang sama dengan stage 2: warna status hanya untuk state/kelas dan selalu
ditemani label teks; seri grafik biasa memakai warna kategorikal.
"""

from datetime import datetime

import plotly.graph_objects as go
from plotly.subplots import make_subplots

STATUS = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b", "neutral": "#898781"}
SERIES = {"compliance": "#2a78d6", "helmet": "#2a78d6", "vest": "#eb6834"}
NODE_COLOR = {"gate1": "#2a78d6", "zoneA": "#eb6834"}
INK, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"

ITEM_LABEL = {"helmet": "Helm", "vest": "Rompi"}

# Kelas classifier -> (label tampilan, kategori status). Alias KURANG_* / BAHAYA ikut dikenali.
CLASS_VIEW = {
    "PATUH": ("Patuh", "good"),
    "TANPA_HELM": ("Tanpa Helm", "serious"),
    "TANPA_ROMPI": ("Tanpa Rompi", "warning"),
    "TANPA_APD": ("Tanpa APD", "critical"),
    "KOSONG": ("Kosong", "neutral"),
    "KURANG_HELM": ("Tanpa Helm", "serious"),
    "KURANG_ROMPI": ("Tanpa Rompi", "warning"),
    "BAHAYA": ("Bahaya", "critical"),
}
CLASS_ORDER = ["PATUH", "TANPA_HELM", "TANPA_ROMPI", "TANPA_APD", "KOSONG"]

# Sensor fisik ESP32: nama field -> (label, satuan)
SENSOR_VIEW = {
    "temp_c": ("Suhu", "°C"),
    "hum": ("Kelembapan", "%"),
    "light_pct": ("Cahaya", "%"),
    "ldr": ("LDR mentah", ""),
    "pir": ("Gerak (PIR)", ""),
    "ir": ("Halangan (IR)", ""),
}
TREND_SENSORS = ["temp_c", "hum", "light_pct"]  # yang digambar sebagai garis tren


def class_view(cls):
    cls = (cls or "").upper()
    return CLASS_VIEW.get(cls, (cls.replace("_", " ").title() or "–", "neutral"))


def _ts(t):
    return datetime.fromtimestamp(t)


def base_layout(fig, ytitle, now, window_s, height=300):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=52, r=16, t=28, b=36),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family='"Inter", system-ui, -apple-system, "Segoe UI", sans-serif', size=12, color=INK),
        legend=dict(orientation="h", y=1.12, x=0, font=dict(color=MUTED), traceorder="normal"),
        hoverlabel=dict(bgcolor="white", bordercolor=AXIS, font=dict(color=INK)),
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=AXIS, tickfont=dict(color=MUTED), showline=True, tickformat="%H:%M:%S" if window_s <= 300 else "%H:%M",
                     type="date", range=[_ts(now - window_s), _ts(now)])
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, tickfont=dict(color=MUTED), zeroline=False,
                     title=dict(text=ytitle, font=dict(color=MUTED)))
    return fig


def empty_note(fig, text):
    fig.add_annotation(text=text, showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper",
                       font=dict(color=MUTED, size=13))
    return fig


def _bins(now, window_s, bin_s):
    start = int((now - window_s) // bin_s * bin_s)
    return list(range(start, int(now) + 1, bin_s))


def compliance_figure(detections, now, window_s, bin_s):
    edges = _bins(now, window_s, bin_s)
    totals = {b: [0, 0] for b in edges}
    for t, _node, persons, compliant in detections:
        b = int(t // bin_s * bin_s)
        if b in totals:
            totals[b][0] += persons
            totals[b][1] += compliant
    xs = [_ts(b) for b in edges if totals[b][0]]
    ys = [round(100 * totals[b][1] / totals[b][0], 1) for b in edges if totals[b][0]]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines+markers", name="Compliance",
                               line=dict(color=SERIES["compliance"], width=2),
                               marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                               hovertemplate="%{x|%H:%M:%S}<br>Compliance %{y:.1f}%<extra></extra>"))
    base_layout(fig, "% orang patuh", now, window_s)
    fig.update_yaxes(range=[0, 105])
    fig.update_layout(hovermode="x", showlegend=False)
    return fig if xs else empty_note(fig, "Menunggu data deteksi dari server vision…")


def violations_figure(events, now, window_s, bin_s):
    edges = _bins(now, window_s, bin_s)
    counts = {item: {b: 0 for b in edges} for item in ITEM_LABEL}
    for e in events:
        if e.get("type") not in ("denied", "alarm"):
            continue
        b = int(e["_rx"] // bin_s * bin_s)
        for item in e.get("missing", []):
            if item in counts and b in counts[item]:
                counts[item][b] += 1
    xs = [_ts(b + bin_s / 2) for b in edges]
    fig = go.Figure([go.Bar(x=xs, y=[counts[item][b] for b in edges], name=label,
                            marker=dict(color=SERIES[item], line=dict(color=SURFACE, width=2), cornerradius=4),
                            hovertemplate=f"%{{x|%H:%M:%S}}<br>{label} kurang: %{{y}}<extra></extra>")
                     for item, label in ITEM_LABEL.items()])
    base_layout(fig, "jumlah kejadian", now, window_s)
    fig.update_layout(barmode="stack", bargap=0.25)
    fig.update_yaxes(rangemode="tozero", dtick=1)
    total = sum(sum(c.values()) for c in counts.values())
    return fig if total else empty_note(fig, "Belum ada pelanggaran (event ditolak/alarm)")


def sensors_figure(sensors, now, window_s, nodes):
    """Tren sensor fisik: satu panel per besaran (suhu, kelembapan, cahaya), satu garis per node."""
    keys = [k for k in TREND_SENSORS if any(k in v for _t, _n, v in sensors)] or TREND_SENSORS
    fig = make_subplots(rows=len(keys), cols=1, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=[f"{SENSOR_VIEW[k][0]} ({SENSOR_VIEW[k][1]})" for k in keys])
    seen = set()
    for node in nodes:
        rows = [(t, v) for t, n, v in sensors if n == node and t >= now - window_s]
        for i, key in enumerate(keys, start=1):
            pts = [(_ts(t), v[key]) for t, v in rows if key in v]
            if not pts:
                continue
            label, unit = SENSOR_VIEW[key]
            fig.add_trace(go.Scatter(x=[p[0] for p in pts], y=[p[1] for p in pts], mode="lines", name=node,
                                     legendgroup=node, showlegend=node not in seen,
                                     line=dict(color=NODE_COLOR.get(node, MUTED), width=2),
                                     hovertemplate=f"%{{x|%H:%M:%S}}<br>{node} · {label} %{{y:.1f}}{unit}"
                                                   "<extra></extra>"), row=i, col=1)
            seen.add(node)
    base_layout(fig, "", now, window_s, height=150 * len(keys) + 60)
    fig.update_annotations(font=dict(color=MUTED, size=12), x=0, xanchor="left")
    fig.update_layout(margin=dict(t=64), legend=dict(y=1.0, yanchor="bottom", x=1, xanchor="right"))
    return fig if seen else empty_note(fig, "Menunggu data sensor dari ESP32 (topic …/sensors)…")


def prediction_figure(predictions, now, window_s, nodes):
    """Pita waktu hasil classifier per node: tiap titik = satu prediksi, warna = kelas (dengan legenda teks)."""
    fig = go.Figure()
    rows = [(t, n, p) for t, n, p in predictions if t >= now - window_s and n in nodes]
    for cls in CLASS_ORDER + sorted({p["cls"] for _t, _n, p in rows} - set(CLASS_ORDER)):
        pts = [(t, n, p) for t, n, p in rows if p["cls"] == cls]
        if not pts:
            continue
        label, kind = class_view(cls)
        fig.add_trace(go.Scatter(
            x=[_ts(t) for t, _n, _p in pts], y=[n for _t, n, _p in pts], mode="markers", name=label,
            marker=dict(symbol="square", size=12, color=STATUS[kind]),
            customdata=[round(100 * (p.get("conf") or 0)) for _t, _n, p in pts],
            hovertemplate=f"%{{x|%H:%M:%S}}<br>%{{y}} · {label} (%{{customdata}}%)<extra></extra>"))
    base_layout(fig, "", now, window_s, height=120 + 60 * len(nodes))
    fig.update_layout(margin=dict(t=48), legend=dict(y=1.02, yanchor="bottom"))
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=list(reversed(nodes)), showgrid=False)
    return fig if rows else empty_note(fig, "Menunggu hasil classifier (detection.prediction)…")


def probs_figure(probs: dict):
    """Bar horizontal peluang tiap kelas untuk prediksi terakhir (kalau classifier mengirim probs)."""
    items = sorted(probs.items(), key=lambda kv: -kv[1])
    labels = [class_view(k)[0] for k, _ in items]
    colors = [STATUS[class_view(k)[1]] for k, _ in items]
    fig = go.Figure(go.Bar(x=[v * 100 for _, v in items], y=labels, orientation="h",
                           marker=dict(color=colors, cornerradius=3), text=[f"{v * 100:.0f}%" for _, v in items],
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    fig.update_layout(height=40 + 28 * len(items), margin=dict(l=8, r=44, t=4, b=4), paper_bgcolor=SURFACE,
                      plot_bgcolor=SURFACE, showlegend=False, bargap=0.35,
                      font=dict(family='"Inter", system-ui, sans-serif', size=12, color=INK))
    fig.update_xaxes(range=[0, 100], visible=False)
    fig.update_yaxes(autorange="reversed", tickfont=dict(color=INK), automargin=True, ticksuffix="  ")
    return fig
