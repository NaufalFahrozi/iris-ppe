"""Grafik Plotly dashboard IRIS (dipakai app.py lewat st.plotly_chart).

Warna status (hijau/kuning/oranye/merah) hanya untuk kelas dan selalu ditemani label teks. Seri biasa memakai tiga warna
kategorikal yang lolos validator buta warna untuk semua pasangan (ΔE terburuk 12,1 deutan, kontras >= 3:1 di putih).
"""

from datetime import datetime

import plotly.graph_objects as go

from rules import ITEM_LABEL

STATUS = {"good": "#1b7a4b", "warning": "#f7ab0a", "serious": "#e0662a", "critical": "#b7242d", "neutral": "#9aa5ad"}
BLUE, ORANGE, TEAL = "#1763a6", "#e0662a", "#00a383"
SERIES = {"helmet": BLUE, "vest": ORANGE}
KIND_COLOR = {"Helm": BLUE, "Rompi": ORANGE, "Helm dan rompi": TEAL}
NODE_COLOR = {"gate1": BLUE, "zoneA": ORANGE}
INK, INK2, GRID, AXIS, SURFACE = "#16202a", "#45525e", "#e3e7ea", "#b9c2c8", "#ffffff"
FONT = 'barlow, "Segoe UI", system-ui, sans-serif'

# Kelas classifier -> (label tampilan, kategori status)
CLASS_VIEW = {
    "PATUH": ("Patuh", "good"),
    "TANPA_HELM": ("Tanpa helm", "serious"),
    "TANPA_ROMPI": ("Tanpa rompi", "warning"),
    "TANPA_APD": ("Tanpa APD", "critical"),
    "KOSONG": ("Kosong", "neutral"),
}
CLASS_ORDER = list(CLASS_VIEW)
MAX_HOLD_S = 3  # jeda antar-prediksi lebih lama dari ini digambar sebagai celah


def class_view(cls):
    cls = (cls or "").upper()
    return CLASS_VIEW.get(cls, (cls.replace("_", " ").capitalize() or "–", "neutral"))


def _ts(t):
    return datetime.fromtimestamp(t)


def base_layout(fig, ytitle="", height=300, legend=False):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=8, r=12, t=34 if legend else 12, b=8),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, font=dict(family=FONT, size=18, color=INK), showlegend=legend,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(color=INK2, size=18), traceorder="normal"),
        hoverlabel=dict(bgcolor="white", bordercolor=AXIS, font=dict(color=INK, family=FONT, size=18)),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont=dict(color=INK2), showline=True, automargin=True)
    fig.update_yaxes(gridcolor=GRID, tickfont=dict(color=INK2), zeroline=False, automargin=True,
                     title=dict(text=ytitle, font=dict(color=INK2, size=18)))
    return fig


def time_axis(fig, now, window_s):
    fig.update_xaxes(type="date", range=[_ts(now - window_s), _ts(now)], nticks=7,
                     tickformat="%H.%M.%S" if window_s <= 180 else "%H.%M")
    return fig


def empty_note(fig, text):
    fig.update_yaxes(showticklabels=False, showgrid=False)
    fig.update_layout(annotations=[dict(text=text, showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper",
                                        font=dict(color=INK2, size=18))])
    return fig


def _bins(now, window_s, bin_s):
    start = int((now - window_s) // bin_s * bin_s)
    return list(range(start, int(now) + 1, bin_s))


def compliance_figure(detections, now, window_s, bin_s, height=300):
    edges = _bins(now, window_s, bin_s)
    totals = {b: [0, 0] for b in edges}
    for t, _node, persons, compliant in detections:
        b = int(t // bin_s * bin_s)
        if b in totals:
            totals[b][0] += persons
            totals[b][1] += compliant
    # potongan waktu yang belum selesai baru berisi beberapa frame, jadi belum dihitung kecuali cuma itu yang ada
    if edges[-1] + bin_s > now and any(totals[b][0] for b in edges[:-1]):
        totals[edges[-1]] = [0, 0]
    # bin tanpa orang = None, supaya garisnya putus dan tidak seolah-olah ada data
    ys = [round(100 * totals[b][1] / totals[b][0], 1) if totals[b][0] else None for b in edges]
    fig = go.Figure(go.Scatter(x=[_ts(b + bin_s / 2) for b in edges], y=ys, mode="lines+markers", name="Deteksi patuh",
                               line=dict(color=BLUE, width=2.5), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                               hovertemplate="%{x|%H.%M.%S}<br>%{y:.0f}% patuh<extra></extra>"))
    time_axis(base_layout(fig, height=height), edges[-1] + bin_s, edges[-1] + bin_s - edges[0])
    fig.update_yaxes(range=[0, 105], tickvals=[0, 25, 50, 75, 100], ticksuffix="%")
    fig.update_layout(hovermode="x")
    return fig if any(y is not None for y in ys) else empty_note(fig, "Belum ada data deteksi")


def violations_figure(events, now, window_s, bin_s, height=300):
    edges = _bins(now, window_s, bin_s)
    counts = {item: {b: 0 for b in edges} for item in ITEM_LABEL}
    for e in events:
        if e.get("type") not in ("denied", "alarm"):
            continue
        b = int(e["_rx"] // bin_s * bin_s)
        for item in e.get("missing", []):
            if item in counts and b in counts[item]:
                counts[item][b] += 1
    fig = go.Figure([go.Bar(x=[_ts(b + bin_s / 2) for b in edges], y=[counts[item][b] for b in edges],
                            name=f"{label} kurang",
                            marker=dict(color=SERIES[item], line=dict(color=SURFACE, width=2), cornerradius=4),
                            hovertemplate=f"%{{x|%H.%M.%S}}<br>{label} kurang: %{{y}}<extra></extra>")
                     for item, label in ITEM_LABEL.items()])
    time_axis(base_layout(fig, height=height, legend=True), edges[-1] + bin_s, edges[-1] + bin_s - edges[0])
    fig.update_layout(barmode="stack", bargap=0.25)
    fig.update_yaxes(rangemode="tozero", tickformat="d", nticks=5)
    return fig if any(any(c.values()) for c in counts.values()) else \
        empty_note(fig, "Tidak ada pelanggaran di rentang ini")


def brightness_figure(brightness, now, window_s, nodes, titles, height=300):
    """Tren kecerahan frame kamera per node (0-100%). Cahaya diukur dari gambar kamera, bukan sensor terpisah."""
    fig = go.Figure()
    step = max(1.0, window_s / 400)  # satu titik per piksel-an sudah cukup
    for node in nodes:
        buckets: dict[int, list] = {}
        for t, n, v in brightness:
            if n == node and t >= now - window_s:
                buckets.setdefault(int(t // step), []).append(v)
        if buckets:
            fig.add_trace(go.Scatter(x=[_ts(b * step) for b in buckets],
                                     y=[100 * sum(v) / len(v) for v in buckets.values()], mode="lines",
                                     name=titles.get(node, node), line=dict(color=NODE_COLOR.get(node, INK2), width=2.5),
                                     hovertemplate=f"%{{x|%H.%M.%S}}<br>{titles.get(node, node)}: %{{y:.0f}}%"
                                                   "<extra></extra>"))
    time_axis(base_layout(fig, height=height, legend=True), now, window_s)
    fig.update_yaxes(range=[0, 100], tickvals=[0, 25, 50, 75, 100], ticksuffix="%")
    fig.update_layout(hovermode="x")
    return fig if fig.data else empty_note(fig, "Belum ada data cahaya dari kamera")


def class_runs(predictions, node, start, now):
    """Prediksi berurutan dengan kelas yang sama digabung: [(kelas, mulai, selesai, rata-rata keyakinan)]."""
    runs = []
    for t, n, p in predictions:
        if n != node or t < start:
            continue
        if runs and t - runs[-1][2] <= MAX_HOLD_S:
            runs[-1][2] = t  # kelas sebelumnya berlaku sampai prediksi ini
            if runs[-1][0] == p["cls"]:
                runs[-1][3].append(p.get("conf"))
                continue
        runs.append([p["cls"], t, t, [p.get("conf")]])
    return [(c, a, max(b, a + 0.2), (lambda v: sum(v) / len(v) if v else None)([x for x in conf if x is not None]))
            for c, a, b, conf in runs]


def class_legend() -> str:
    """Legenda pita kelas sebagai HTML; legenda Plotly memakan lebar grafik di layar kecil."""
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{STATUS[kind]}"></i>{label}</span>' for label, kind in map(class_view, CLASS_ORDER)) + "</div>"


def prediction_figure(predictions, now, window_s, nodes, titles, height=300):
    """Pita waktu kelas classifier per node."""
    fig = go.Figure()
    rows = [(node, *run) for node in nodes for run in class_runs(predictions, node, now - window_s, now)]
    for cls in CLASS_ORDER + sorted({r[1] for r in rows} - set(CLASS_ORDER)):
        mine = [r for r in rows if r[1] == cls]
        if not mine:
            continue
        label, kind = class_view(cls)
        fig.add_trace(go.Bar(
            base=[_ts(a) for _n, _c, a, _b, _p in mine], x=[(b - a) * 1000 for _n, _c, a, b, _p in mine],
            y=[titles.get(n, n) for n, *_ in mine], orientation="h", name=label, width=0.62,
            marker=dict(color=STATUS[kind], line=dict(width=0)),
            customdata=[(f"{b - a:.0f} detik", f", yakin {p * 100:.0f}%" if p is not None and cls != "KOSONG" else "")
                        for _n, _c, a, b, p in mine],
            hovertemplate=f"%{{y}}<br>{label} selama %{{customdata[0]}}%{{customdata[1]}}<extra></extra>"))
    time_axis(base_layout(fig, height=height), now, window_s)
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=[titles.get(n, n) for n in reversed(nodes)],
                     showgrid=False, tickfont=dict(color=INK))
    return fig if rows else empty_note(fig, "Belum ada hasil classifier")


def per_hour_figure(table, height=380):
    """Jumlah pelanggaran per jam dalam sehari, ditumpuk menurut APD yang kurang."""
    fig = go.Figure([go.Bar(x=list(table.index), y=table[kind], name=kind,
                            marker=dict(color=KIND_COLOR[kind], line=dict(color=SURFACE, width=2), cornerradius=4),
                            hovertemplate=f"Pukul %{{x}}.00–%{{x}}.59<br>{kind}: %{{y}}<extra></extra>")
                     for kind in table.columns])
    base_layout(fig, height=height, legend=True)
    fig.update_layout(barmode="stack", bargap=0.18)
    fig.update_xaxes(range=[-0.6, 23.6], tickvals=list(range(0, 24, 3)),
                     ticktext=[f"{h:02d}.00" for h in range(0, 24, 3)])
    fig.update_yaxes(rangemode="tozero", tickformat="d", nticks=6)
    return fig if table.to_numpy().sum() else empty_note(fig, "Tidak ada pelanggaran di rentang ini")


def durations_figure(counts, height=380):
    fig = go.Figure(go.Bar(x=[c for c, _ in counts], y=[n for _, n in counts], marker=dict(color=BLUE, cornerradius=4),
                           text=[str(n) if n else "" for _, n in counts], textposition="outside", cliponaxis=False,
                           hovertemplate="%{x} detik: %{y} pelanggaran<extra></extra>"))
    base_layout(fig, height=height)
    fig.update_layout(bargap=0.3, margin=dict(t=30))
    fig.update_xaxes(title=dict(text="lama pelanggaran (detik)", font=dict(color=INK2, size=18)), type="category")
    fig.update_yaxes(rangemode="tozero", tickformat="d", nticks=5)
    return fig if sum(n for _, n in counts) else empty_note(fig, "Belum ada pelanggaran zona yang selesai")


def confusion_figure(matrix, classes, height=430):
    """Confusion matrix data uji; warna = porsi dari baris (label sebenarnya)."""
    names = [class_view(c)[0] for c in classes]
    share = [[v / (sum(row) or 1) for v in row] for row in matrix]
    fig = go.Figure(go.Heatmap(z=share, x=names, y=names, text=matrix, texttemplate="%{text}", textfont=dict(size=20),
                               colorscale=[[0, "#f1f4f6"], [0.5, "#84b0d6"], [1, BLUE]], zmin=0, zmax=1, showscale=False,
                               xgap=3, ygap=3,
                               hovertemplate="Sebenarnya %{y}, ditebak %{x}<br>%{text} baris (%{z:.0%})<extra></extra>"))
    base_layout(fig, height=height)
    fig.update_xaxes(title=dict(text="tebakan model", font=dict(color=INK2, size=18)), showline=False)
    fig.update_yaxes(title=dict(text="sebenarnya", font=dict(color=INK2, size=18)), autorange="reversed", showgrid=False)
    return fig
