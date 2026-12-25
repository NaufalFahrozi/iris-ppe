"""Mengubah isi Store menjadi data siap gambar untuk layar gerbang dan zona (ui/live.js).

Semua kalimat dan keputusan tampilan dibuat di sini, bukan di JavaScript, supaya bisa diuji tanpa browser
(test_view.py). Aturan yang dijaga:
  - Papan putusan mengikuti state yang DILAPORKAN ESP32, bukan tebakan dari prediksi model.
  - Data kamera/model yang sudah lama tidak ditampilkan sebagai data langsung.
  - Tidak ada angka pengganti: yang tidak ada dikirim sebagai None dan digambar "belum ada data".
"""

import json
import math
import time
from functools import lru_cache
from pathlib import Path

from features import MODEL_FEATURES
from rules import (DEVICE_EVENTS, EVENT_LABEL, OPEN_WINDOW_S, STATE_VIEW, ZONE_ALARM_S, ZONE_EMPTY_S, ZONE_WARN_S,
                   missing_text, seconds_text)
from store import STATUS_STALE_S, number

METRICS_JSON = Path(__file__).resolve().parents[1] / "docs" / "assets" / "classifier" / "metrics.json"

HEARTBEAT_STALE_S = 5   # lebih awal dari batas FAULT di ESP32
DETECTION_STALE_S = 3   # detection normalnya datang ±5 kali per detik
EXPLAIN_STALE_S = 3
CONNECT_S = 10          # selama ini sejak dashboard dibuka, sambungan yang belum ada dianggap masih dicari
RIBBON_S = 120
MAX_PEOPLE = 4
MAX_RECENT = 5
# Di bawah kecerahan ini hasilnya diberi peringatan. Dasarnya data uji classifier: 182 baris di bawah 0,15 dijawab benar
# 73%, sedangkan 527 baris di atas 0,55 dijawab benar 84% (docs/testing-log.md)
DARK = 0.15
LATE_S = 5  # kabar ESP32 lebih lama dari ini baru disebut di Rincian
EVENT_TONE = {"granted": "ok", "denied": "stop", "warning": "warn", "alarm": "stop", "cleared": "ok", "fault": "fault",
              "recovered": "ok", "offline": "off", "online": "ok"}
MARK = {"ok": "✓", "stop": "✕", "warn": "!", "fault": "–", "off": "–"}

CLASS_LABEL = {"PATUH": "Patuh", "TANPA_HELM": "Tanpa helm", "TANPA_ROMPI": "Tanpa rompi", "TANPA_APD": "Tanpa helm dan rompi",
               "KOSONG": "Kosong"}
MODEL_LABEL = {"logistic_regression": "Logistic Regression", "random_forest": "Random Forest",
               "decision_tree": "Decision Tree", "rule": "Aturan geometri", "sim": "Peluang buatan simulasi"}
FEATURE_GROUPS = [(name, sum(f.startswith(prefix) for f in MODEL_FEATURES), about) for name, prefix, about in (
    ("Helm", "hel_", "keyakinan, letak, ukuran, jumlah"), ("Rompi", "vest_", "keyakinan, letak, ukuran, jumlah"),
    ("Kepala", "head_", "terlihat tanpa helm atau tidak"))]
DOUBT_S = 6  # ditolak selama ini: tawarkan kemungkinan kameranya salah lihat
MODEL_CLASSES = ("PATUH", "TANPA_HELM", "TANPA_ROMPI", "TANPA_APD")


def class_label(cls) -> str:
    cls = str(cls or "")
    return CLASS_LABEL.get(cls, cls.replace("_", " ").capitalize())


def _in_sentence(cls) -> str:
    label = class_label(cls)
    return label[:1].lower() + label[1:]  # "tanpa APD", bukan "tanpa apd"


@lru_cache(maxsize=2)
def _read_metrics(path: str, _mtime: float) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_metrics(path: Path = METRICS_JSON) -> dict:
    """metrics.json hasil training, dibaca ulang kalau berkasnya berubah. {} kalau tidak ada."""
    try:
        return _read_metrics(str(path), path.stat().st_mtime)
    except OSError:
        return {}


def is_sim(snap: dict, node: str) -> bool:
    """True kalau datanya buatan: mode simulasi dashboard, atau sim_publisher.py di jalur live."""
    hb, pred = snap["heartbeat"] or {}, snap["latest_prediction"].get(node) or {}
    return hb.get("source") == "sim" or pred.get("model") == "sim"


def node_state(snap: dict, node: str, now: float) -> str | None:
    """State yang dilaporkan ESP32, "OFFLINE" kalau statusnya basi, None kalau belum pernah ada status."""
    s = snap["nodes"].get(node)
    if not s:
        return None
    return str(s.get("state", "OFFLINE")) if now - s["_rx"] <= STATUS_STALE_S else "OFFLINE"


def state_since(snap, node, state, now) -> float | None:
    """Kapan state yang sekarang mulai terlihat. Untuk OFFLINE: kabar terakhir dari alatnya."""
    last = next((s for s in reversed(snap["states"]) if s[1] == node), None)
    if last is None or state is None:
        return None
    return last[0] if last[2] == state else last[3] if state == "OFFLINE" else None


def is_dark(snap, node, now) -> bool:
    light = snap["latest_brightness"].get(node)
    return bool(light and now - light[0] <= DETECTION_STALE_S and light[1] < DARK)


def vision_on(snap: dict, now: float) -> bool:
    hb = snap["heartbeat"]
    return hb is not None and now - hb["_rx"] <= HEARTBEAT_STALE_S


def vision_chip(snap: dict, node: str | None, now: float) -> tuple[str, str, str]:
    """(tulisan, jenis, keterangan). Heartbeat dipakai bersama semua proses vision, jadi di halaman sebuah node yang
    menentukan adalah detection node itu."""
    if not vision_on(snap, now):
        return "Server vision mati", "bad", ""
    if node and now - snap["latest_persons"].get(node, (0, []))[0] > HEARTBEAT_STALE_S:
        return "Kamera tidak mengirim", "bad", "Heartbeat yang masuk berasal dari vision untuk titik lain"
    fps = number(snap["heartbeat"].get("fps"))
    return "Vision" if fps is None else f"Vision {fps:.0f} FPS", "ok", "Heartbeat server vision masuk"


def build(snap: dict, node: str, now: float, *, preview_ports=(), metrics: dict | None = None) -> dict:
    zone = not node.startswith("gate")
    status = snap["nodes"].get(node) or {}
    state = node_state(snap, node, now)
    seen_at, persons = snap["latest_persons"].get(node, (0, []))
    camera_live = now - seen_at <= DETECTION_STALE_S
    pred = snap["latest_prediction"].get(node)
    if not camera_live:
        persons = []
    if not pred or now - pred["_rx"] > DETECTION_STALE_S:
        pred = None
    explain = snap["latest_explain"].get(node)
    if not explain or now - explain["_rx"] > EXPLAIN_STALE_S or not persons:
        explain = None

    light, dark = snap["latest_brightness"].get(node), is_dark(snap, node, now)
    spots = _spots(persons)
    # durasi dari detection lebih segar (±5 Hz) daripada status ESP32 (saat berubah / tiap 5 s)
    violation = pred.get("violation_s") if pred else status.get("violation_s")
    violation = number(violation) or 0.0
    since = state_since(snap, node, state, now)
    held = max(0.0, now - since) if since else 0.0
    return {
        "tick": now, "node": node, "mode": "zone" if zone else "gate", "sim": is_sim(snap, node),
        "board": _board(zone, state, status, persons, violation, vision_on(snap, now), spots,
                        since, now, dark, camera_live or not seen_at),
        "people": spots, "recent": recent(snap["recent"], node),
        "since": time.strftime("%H.%M", time.localtime(snap["started"])),
        "dark": dark, "timer": _timer(state, violation, held),
        "gate": {"position": status.get("gate") if state not in (None, "OFFLINE") else None},
        "zone": {"warn": ZONE_WARN_S, "alarm": ZONE_ALARM_S, "seconds": violation,
                 "known": state not in (None, "OFFLINE", "FAULT")},
        "camera": _camera(persons, camera_live, light, now, list(preview_ports)),
        "explain": _explain(explain, spots, pred),
        "model": _model(pred, explain, metrics or {}),
        "device": _device(zone, node, state, status, now, is_sim(snap, node)),
        "ribbon": ribbon(snap["states"], node, now),
        "totals": _totals(snap["totals"].get(node, {}), zone),
    }


# ---------- Papan putusan ----------
def _board(zone, state, status, persons, violation, vision, spots=(), since=None, now=0.0, dark=False, camera_live=True):
    missing = status.get("missing") or []
    item = missing_text(missing)
    count = status.get("person_count") or 0
    cls = str(status.get("cls") or "").upper()
    ppe = _ppe(state, missing, count)
    where, need = _point_out(spots, missing)
    tone = STATE_VIEW.get(state, ("off", ""))[0] if state else "none"
    held = max(0.0, now - since) if since else 0.0
    from_when = f" sejak {time.strftime('%H.%M.%S', time.localtime(since))}" if since else ""
    place, box = ("zona", "Kotak zona") if zone else ("gerbang", "Kotak gerbang")

    def board(title, reason, detail="", tone=tone):
        return {"tone": tone, "title": title, "reason": reason, "detail": detail, "ppe": ppe,
                "can_reset": state in ("DENIED", "ALARM")}

    if state is None:
        return board("Belum ada data", f"{box} belum mengirim kabar",
                     "Nyalakan kotak dan kameranya, atau pilih Simulasi di menu kanan atas.")
    if state == "OFFLINE":
        return board("Zona tidak terpantau" if zone else "Palang tidak terpantau", f"Awasi {place} langsung",
                     f"{box} terputus{from_when}. Cek listrik dan WiFi-nya.")
    if state == "FAULT":
        effect = "Alarm zona tidak bekerja" if zone else "Palang tertutup"
        if vision:
            return board("Data terputus", f"{effect}{from_when}", f"Kamera hidup, tapi datanya tidak sampai ke {box.lower()}. Cek internet.")
        return board("Kamera mati", f"{effect}{from_when}", "Cek kabel webcam dan program IRIS vision di laptop. " +
                     ("Awasi zona langsung sampai gambar kembali." if zone else "Pemeriksaan jalan lagi setelah gambar kembali."))

    blind = "Gambar kamera terhenti"  # beberapa detik sebelum ESP32 menyatakan FAULT
    if not camera_live and state == "IDLE":
        return board("Tunggu sebentar", blind, "Palang belum dibuka sampai gambar kembali.", tone="warn")
    if not camera_live and state == "DENIED":
        return board("Gerbang terkunci", blind, "Palang tetap tertutup sampai gambar kembali.")
    if not camera_live and state == "NORMAL":
        return board("Zona tidak terlihat", blind, "Awasi zona langsung sampai gambar kembali.", tone="warn")

    if state == "GRANTED":
        closing = f"Minta {'mereka' if count > 1 else 'ia'} segera lewat. Palang tidak menunggu orang di bawahnya."
        if not camera_live:
            return board("Gerbang terbuka", blind, closing, tone="warn")
        if dark:
            return board("Gerbang terbuka", "Gambar gelap, periksa orangnya langsung",
                         "Tahan orangnya kalau helm atau rompinya tidak ada. Palang tidak menunggu orang di bawahnya.", tone="warn")
        return board("Gerbang terbuka", "Helm dan rompi dipakai" if count <= 1 else
                     f"{_everyone(count)} memakai helm dan rompi", closing)
    if state == "DENIED":
        if held >= DOUBT_S and where:  # kamera bisa salah, jadi petugas diberi langkah berikutnya
            return board("Gerbang terkunci", where, "Sudah dipakai? Minta menghadap kamera, tidak tertutup barang atau orang lain.")
        if where:
            return board("Gerbang terkunci", where, f"Minta {_who(spots)} {need}. Palang terbuka sendiri setelah semua lengkap.")
        bad = sum(1 for p in persons if not (p.get("helmet") and p.get("vest")))
        return board("Gerbang terkunci", f"{item} tidak dipakai" if item else f"Kelas tidak dikenal: {cls or '-'}",
                     f"{bad} dari {len(persons)} orang belum lengkap. Palang menunggu semuanya lengkap."
                     if len(persons) > 1 and bad else "Palang terbuka setelah helm dan rompi dipakai.")
    if state == "IDLE":
        if status.get("held"):
            return board("Tunggu sebentar", "Data kamera tersendat" if status["held"] == "data" else
                         "Memeriksa orang yang baru datang", "Palang belum dibuka sampai hasilnya pasti.")
        if cls == "PATUH":
            return board("Palang ditutup lagi", "Helm dan rompi lengkap", "Terbuka lagi sebentar lagi kalau orangnya masih di sini.")
        if dark:
            return board("Gerbang siap", "Gambar gelap, nyalakan lampu", "Kamera bisa tidak melihat orang yang datang.", tone="warn")
        return board("Gerbang siap", "Belum ada orang di depan kamera", "Palang terbuka untuk orang yang memakai helm dan rompi.")

    warn, alarm = f"{ZONE_WARN_S:.0f}", f"{ZONE_ALARM_S:.0f}"
    if state == "NORMAL":
        if dark:
            return board("Zona gelap", "Pelanggaran bisa tidak terlihat kamera", "Nyalakan lampu atau awasi zona langsung.", tone="warn")
        if item:
            return board("Zona aman", f"{item} baru saja tidak terlihat",
                         f"Di bawah {warn} detik belum dihitung pelanggaran.")
        return board("Zona aman", "Tidak ada orang di zona" if not count else "Helm dan rompi dipakai" if count == 1
                     else f"{_everyone(count)} memakai helm dan rompi")
    if cls == "KOSONG" and state in ("WARNING", "ALARM"):  # masa tunggu ZONE_EMPTY_HOLD_MS di firmware
        return board("Peringatan" if state == "WARNING" else "Alarm", "Orangnya baru saja hilang dari kamera",
                     f"Berhenti sendiri kalau zona tetap kosong {ZONE_EMPTY_S:.0f} detik.")
    worn = where or (f"{item} tidak dipakai" if item else f"Kelas tidak dikenal: {cls or '-'}")
    call = f"Hubungi pengawas zona agar {_who(spots)} {need}." if where else "Hubungi pengawas zona."
    if state == "WARNING":
        return board("Peringatan", worn, call)
    if state == "ALARM":
        return board("Alarm", worn, f"{call} " + (f"Tanpa helm dan rompi langsung alarm, tidak menunggu {alarm} detik."
                     if len(missing) > 1 and violation < ZONE_ALARM_S else "Alarm berhenti setelah semua lengkap."))
    return board(state.capitalize(), "State ini belum dikenal dashboard")


def _who(spots) -> str:
    return "mereka" if sum(1 for s in spots if s["lack"]) > 1 else "ia"


def _timer(state, violation, held) -> dict | None:
    """Satu-satunya angka waktu di papan: kapan palang menutup, berapa lama lagi alarm, atau sudah berapa lama."""
    if state == "GRANTED":
        return {"value": f"{min(OPEN_WINDOW_S, max(1, math.ceil(OPEN_WINDOW_S - held))):.0f}", "label": "detik lagi palang menutup"}
    if state == "WARNING" and violation < ZONE_ALARM_S:
        return {"value": f"{math.ceil(ZONE_ALARM_S - violation)}", "label": "detik lagi alarm"}
    if state in ("WARNING", "ALARM") and violation:
        return {"value": f"{violation:.0f}" if violation < 100 else f"{violation / 60:.0f}",
                "label": f"{'detik' if violation < 100 else 'menit'} tanpa APD lengkap"}
    return None


def _everyone(count) -> str:
    return "Keduanya" if count == 2 else f"Semua {count} orang"


def side_names(count: int) -> list[str]:
    """Sebutan letak dari kiri ke kanan gambar. Lebih dari tiga orang diberi nomor, sama dengan nomor di gambarnya."""
    if count <= 3:
        return [[], [""], ["kiri", "kanan"], ["kiri", "tengah", "kanan"]][count]
    return [f"nomor {i}" for i in range(1, count + 1)]


def _spots(persons) -> list[dict]:
    """Orang di gambar, dari kiri ke kanan. `side` kosong kalau letaknya tidak dikirim server vision."""
    xs = [number(p.get("x")) for p in persons]
    placed = bool(persons) and None not in xs
    order = sorted(range(len(persons)), key=lambda i: xs[i]) if placed else range(len(persons))
    names = side_names(len(persons)) if placed else [""] * len(persons)
    out = []
    for n, i in enumerate(order):
        p, secs = persons[i], number(persons[i].get("violation_s")) or 0.0
        lack = [k for k in ("helmet", "vest") if not p.get(k)]
        out.append({"id": p.get("id"), "x": min(1.0, max(0.0, xs[i])) if placed else round((n + 0.5) / len(persons), 3),
                    "side": names[n], "helmet": "helmet" not in lack, "vest": "vest" not in lack, "lack": lack,
                    "tag": (f"{n + 1}. " if len(persons) > 3 and placed else "") + (_lack_text(lack) if lack else "Lengkap"), "seconds": secs if lack else 0.0})
    return out


def _lack_text(lack) -> str:
    return "Tanpa " + missing_text(lack).lower()


def _point_out(spots, missing) -> tuple[str, str]:
    """(siapa yang kurang apa, yang harus ia lakukan). Kosong kalau letaknya tidak ada, atau gambar kamera sudah berbeda
    dari yang dilaporkan ESP32: papan putusan tidak boleh mendahului alatnya."""
    bad = [s for s in spots if s["lack"]]
    if not bad or {k for s in bad for k in s["lack"]} != set(missing) or not (len(spots) == 1 or bad[0]["side"]):
        return "", ""
    lacks = {tuple(s["lack"]) for s in bad}
    item = missing_text(missing).lower()
    need = f"memakai {item}" if len(lacks) == 1 else "melengkapi APD"
    if len(spots) == 1:
        return f"{missing_text(missing)} tidak dipakai", need
    if len(bad) == len(spots) and len(lacks) == 1:
        return f"{'Keduanya' if len(bad) == 2 else 'Semuanya'} tanpa {item}", need
    if len(bad) > 2:
        return (f"{len(bad)} orang belum lengkap" if len(bad) == len(spots) else
                f"{len(bad)} dari {len(spots)} orang belum lengkap"), need
    who = [f"{s['side']} {_lack_text(s['lack']).lower()}" for s in bad]
    if len(spots) > 3:
        return ", ".join(who).capitalize(), need
    return "Di " + ", di ".join(who), need


def event_text(event) -> str:
    """APD yang kurang di sebuah event. ESP32 hanya mengirim gabungannya, jadi kalau orangnya banyak itu disebut."""
    missing, count = event.get("missing") or [], event.get("person_count") or 0
    if not missing or event.get("type") in DEVICE_EVENTS:  # gangguan alat bukan salah orang di depan kamera
        return ""
    return f"{count:.0f} orang, ada yang kurang {missing_text(missing).lower()}" if count > 1 else _lack_text(missing)


def recent(events, node, limit=MAX_RECENT) -> list[dict]:
    """Event terbaru sebuah node, yang paling baru di depan."""
    mine = [e for e in events if e["node"] == node][:limit]
    return [{"time": f"{time.strftime('%H.%M.%S', time.localtime(e['_rx']))}", "tone": EVENT_TONE.get(e["type"], "off"),
             "label": EVENT_LABEL.get(e["type"], e["type"]), "what": event_text(e)} for e in mine]


def health(snap, node, now, broker=None) -> dict:
    """Satu kalimat: bisa dipercaya atau tidak layar ini. `broker` None berarti simulasi, tanpa broker.

    Sebab yang paling hulu disebut lebih dulu: tanpa broker, kabar kamera dan ESP32 juga tidak sampai."""
    waiting = now - snap["started"] < CONNECT_S
    box = "kotak gerbang" if node.startswith("gate") else "kotak zona"
    if broker is False:
        return {"tone": "wait", "text": "Menyambung ke broker"} if waiting else \
            {"tone": "bad", "text": "Broker terputus, cek internet"}
    camera = vision_chip(snap, node, now)[1] == "ok"
    state = node_state(snap, node, now)
    board = state not in (None, "OFFLINE")
    if camera and board:
        if state == "FAULT":
            return {"tone": "bad", "text": f"Data kamera tidak sampai ke {box}"}
        return {"tone": "ok", "text": "Gerbang tersambung" if node.startswith("gate") else "Zona tersambung"}
    if waiting and state is None:
        return {"tone": "wait", "text": f"Menunggu kamera dan {box}"}
    lost = [n for n in snap["nodes"] if node_state(snap, n, now) == "OFFLINE"]
    if len(lost) > 1 and node in lost:
        return {"tone": "bad", "text": f"{'' if camera else 'Kamera dan '}{len(lost)} kotak terputus"}
    return {"tone": "bad", "text": f"{box.capitalize()} terputus" if camera else "Kamera mati" if board else
            f"Kamera dan {box} terputus"}


def _ppe(state, missing, count):
    """Helm/rompi orang terburuk menurut ESP32: "ok", "missing", atau "unknown"."""
    if state in (None, "OFFLINE", "FAULT") or not count:
        return {"helmet": "unknown", "vest": "unknown"}
    return {k: "missing" if k in missing else "ok" for k in ("helmet", "vest")}


# ---------- Empat langkah ----------
def _camera(persons, live, light, now, ports):
    people = [{"id": p.get("id"), "helmet": bool(p.get("helmet")), "vest": bool(p.get("vest")),
               "label": class_label(str(p.get("cls") or "").upper()),
               "violation": f"{seconds_text(p['violation_s'])} detik"
               if isinstance(p.get("violation_s"), (int, float)) and p["violation_s"] > 0 else ""}
              for p in persons]
    # pelanggar dulu, supaya tidak terpotong kalau orangnya banyak
    people.sort(key=lambda p: p["helmet"] and p["vest"])
    return {"live": live, "count": len(persons), "people": people[:MAX_PEOPLE],
            "light": f"{light[1] * 100:.0f}%" if live and light and now - light[0] <= DETECTION_STALE_S else None,
            "ports": ports}


def _value_text(v, feature=""):
    if v is None:
        return ""
    if feature.endswith("_n"):  # jumlah item
        return f"{v:.0f}"
    if v == -1:  # features.MISSING_VALUE: posisi item yang tidak terdeteksi
        return "tidak ada"
    return str(int(v)) if v == int(v) and abs(v) >= 1 else f"{v:.2f}".replace(".", ",")


def _name(side) -> str:
    return "Orang di area" if not side else f"Orang {side}" if side.startswith("nomor") else f"Orang di {side}"


def _reason_text(feature, label, v) -> str:
    """Ciri model sebagai kalimat. Yang tidak punya padanan sehari-hari tetap memakai nama dan nilainya."""
    part, _, what = str(feature).partition("_")
    item = {"hel": "Helm", "vest": "Rompi", "head": "Kepala"}.get(part)
    if v is not None and item and feature == "head_hel_iou":
        return f"Helm menutupi {100 * max(0.0, v):.0f}% kepala"
    if v is not None and item and what in ("conf", "n", "ioa"):
        if v <= 0:
            return f"{item} tidak terlihat" if what == "conf" else f"Jumlah {item.lower()} 0" if what == "n" else \
                f"Tidak ada {item.lower()} di badan"
        return f"{item} terlihat, yakin {100 * v:.0f}%" if what == "conf" else f"Jumlah {item.lower()} {v:.0f}" \
            if what == "n" else f"{100 * v:.0f}% {item.lower()} di area badan"
    label = label[:1].upper() + label[1:]
    return f"{label}: {_value_text(v, feature)}" if v is not None else label


def _explain(explain, spots, pred):
    out = {"rows": [], "zero": 0.2, "for": "", "note": "", "groups": FEATURE_GROUPS, "total": len(MODEL_FEATURES)}
    if explain:
        # satu skala untuk dua arah; `zero` = letak garis nol dari kiri, digeser menurut data
        pos = max(0.0, *(r["contrib"] for r in explain["top"]))
        neg = max(0.0, *(-r["contrib"] for r in explain["top"]))
        zero = min(0.8, max(0.2, neg / (pos + neg))) if pos + neg else 0.2
        scale = max(pos / (1 - zero), neg / zero) or 1.0
        who = _name(next((s["side"] for s in spots if s["id"] == explain["track"]), "") if len(spots) > 1 else "")
        out["for"] = f"{who}: {_in_sentence(explain['cls'])}"
        out["zero"] = round(zero, 4)
        out["rows"] = [{"label": r["label"][:1].upper() + r["label"][1:], "value": _value_text(r["value"], r["feature"]),
                        "say": _reason_text(r["feature"], r["label"], r["value"]),
                        "pro": round(max(0.0, r["contrib"]) / (scale * (1 - zero)), 4),
                        "con": round(max(0.0, -r["contrib"]) / (scale * zero), 4),
                        "text": f"{r['contrib']:+.1f}".replace(".", ",").replace("-", "−")} for r in explain["top"]]
    elif not pred:
        out["note"] = "Belum ada data dari kamera."
    elif not spots:
        out["note"] = "Tidak ada orang, jadi tidak ada yang dinilai."
    else:
        out["note"] = "Alasan per ciri belum dikirim server vision."
    return out


def _model(pred, explain, metrics):
    if not pred:
        return {"shift": "", "cls": None, "conf": None, "name": "", "probs": _no_probs(), "score": ""}
    probs = pred.get("probs")
    if not (isinstance(probs, dict) and probs) and explain and explain["cls"] == pred["cls"]:
        probs = explain["p"]
    probs = probs if isinstance(probs, dict) else {}
    order = [c for c in CLASS_LABEL if c in probs]
    name = str(pred.get("model") or "")
    score = ""
    chosen = (metrics.get("models") or {}).get(name) if name and name == metrics.get("selected_model") else None
    if chosen and isinstance(chosen.get("f1_macro"), (int, float)):
        score = f"F1 {chosen['f1_macro']:.2f} di data uji".replace(".", ",")
    empty = pred["cls"] == "KOSONG"
    # Keputusan mengikuti mayoritas 1 detik terakhir, jadi sesaat bisa berbeda dari peluang tertinggi. Itu ditulis apa adanya
    known = {c: probs[c] for c in order if isinstance(probs[c], (int, float))}
    top = max(known, key=known.get) if known else pred["cls"]
    shift = "" if empty or top == pred["cls"] else f"Mulai berubah ke {_in_sentence(top)} {known[top] * 100:.0f}%"
    return {"shift": shift, "cls": class_label(pred["cls"]), "conf": None if empty or pred["conf"] is None else round(pred["conf"] * 100),
            "name": MODEL_LABEL.get(name, name.replace("_", " ")), "score": score, "empty": empty,
            "probs": _no_probs() if empty or not order else
            [{"label": class_label(c), "p": p, "pct": pct, "chosen": c == pred["cls"]}
             for (c, p), pct in zip(known.items(), percents(list(known.values()), list(known).index(pred["cls"]) if pred["cls"] in known else 0))]}


def percents(values, keep=0) -> list[int]:
    """Bulatkan peluang ke persen dengan jumlah tetap 100, supaya tidak tertulis 101%. Nilai ke-`keep` dibulatkan biasa
    karena angkanya juga tertulis di tempat lain; selisihnya ditanggung yang lain (sisa terbesar)."""
    total = sum(values)
    if not total:
        return [0] * len(values)
    exact = [100 * v / total for v in values]
    out = [round(x) if i == keep else int(x) for i, x in enumerate(exact)]
    rest = sorted((i for i in range(len(out)) if i != keep), key=lambda i: out[i] - exact[i])
    for i in rest[:100 - sum(out)]:
        out[i] += 1
    return out


def _no_probs():
    """Nama kelas tanpa angka: tetap menjelaskan pilihan model walau belum ada yang dinilai."""
    return [{"label": class_label(c), "p": None, "pct": None, "chosen": False} for c in MODEL_CLASSES]


def _device(zone, node, state, status, now, sim=False):
    """Keluaran alat menurut tabel state di docs/design.md 4.1-4.2. ESP32 hanya melaporkan state, palang, dan kelas."""
    if state in (None, "OFFLINE"):
        age = now - status["_rx"] if "_rx" in status else None
        return {"known": False, "age": None if age is None or age > 3000 else f"Status terakhir {age:.0f} detik lalu"}
    leds = {"GRANTED": "green", "NORMAL": "green", "WARNING": "yellow", "FAULT": "yellow", "DENIED": "red",
            "ALARM": "red"}
    buzzer = {"GRANTED": "Satu bip", "DENIED": "Bip berulang", "ALARM": "Bip berulang"}
    conf = status.get("conf")
    received = class_label(str(status.get("cls") or "").upper())
    return {"known": True, "state": state, "led": leds.get(state), "blink": state == "FAULT",
            "buzzer": buzzer.get(state, "Diam"),
            "servo": None if zone else ("Terbuka 90°" if status.get("gate") == "open" else "Tertutup 0°"),
            "oled": oled_lines(node, state, status, sim), "test": status.get("source") == "test",
            "received": f"{received} {conf * 100:.0f}%" if received and isinstance(conf, (int, float)) and
            received != "Kosong" else received,
            "late": now - status["_rx"] > LATE_S,
            "age": f"{seconds_text(max(0.0, now - status['_rx']))} detik lalu"}


def oled_lines(node, state, status, sim=False) -> list[str]:
    """Isi OLED menurut drawDisplay() di firmware/src/display.cpp: [kepala, judul, baris 1, baris 2]."""
    missing, cls, conf = status.get("missing") or [], str(status.get("cls") or ""), status.get("conf")
    item = " + ".join(n for k, n in (("helmet", "HELM"), ("vest", "ROMPI")) if k in missing) or f"kelas {cls}"
    ml = {"ml": "ML", "rule": "RULE", "test": "TEST"}.get(status.get("driver"), "ML")
    pred = f"{ml} {cls}" + (f" {conf * 100:.0f}%" if isinstance(conf, (int, float)) else "") if cls else ""
    held = "Orang tidak terlihat" if cls.lower() == "kosong" else f"{item} {float(status.get('violation_s') or 0):.0f}s"
    title, line1, line2 = {
        "FAULT": ("OFFLINE", "Vision tidak aktif",
                  "Gerbang terkunci" if node.startswith("gate") else "Monitoring berhenti"),
        "IDLE": ("TUNGGU", "Data tersendat" if status.get("held") == "data" else "Memeriksa orang", "")
        if status.get("held") else ("SIAP", "Silakan mendekat", ""),
        "GRANTED": ("MASUK", "APD lengkap", pred),
        "DENIED": ("DITOLAK", f"Kurang: {item}", pred),
        "NORMAL": ("AMAN", f"Orang: {status.get('person_count', 0)}", pred),
        "WARNING": ("AWAS", held, pred),
        "ALARM": ("ALARM!", held, pred),
    }.get(state, (state, "", ""))
    return [f"IRIS {node} [{'SIM' if sim else 'TEST' if status.get('source') == 'test' else 'LIVE'}] *", title, line1, line2]


# ---------- Baris bawah ----------
def ribbon(states, node, now, window=RIBBON_S) -> list[dict]:
    """Potongan state node selama `window` detik terakhir, posisi dalam persen lebar pita."""
    mine, start, out = [s for s in states if s[1] == node], now - window, []
    for i, (t0, _node, state, last) in enumerate(mine):
        # status dikirim tiap 5 s, jadi state terakhir dianggap berlaku sampai sekarang selama belum basi
        t1 = now if i == len(mine) - 1 and now - last <= STATUS_STALE_S else last
        a, b = max(t0, start), min(t1, now)
        if b <= a:
            continue
        tone, label = STATE_VIEW.get(state, ("off", state))
        out.append({"tone": tone, "label": label, "mark": MARK.get(tone, ""), "left": round(100 * (a - start) / window, 2),
                    "width": round(100 * (b - a) / window, 2)})
    return out


def summary(snap, node, now) -> dict:
    """Satu baris keadaan node lain, supaya pelanggaran di sana tetap terlihat dari halaman ini."""
    state = node_state(snap, node, now)
    tone, label = STATE_VIEW.get(state, ("off", "Belum ada data" if state is None else state))
    item = missing_text((snap["nodes"].get(node) or {}).get("missing"))
    if tone in ("ok", "idle") and is_dark(snap, node, now):
        tone, label = "warn", "Gelap"
    return {"tone": tone, "label": label, "reason": f"{item} tidak dipakai" if item and tone in ("stop", "warn") else ""}


def _totals(t, zone):
    persons = t.get("persons", 0)
    rate = f"{100 * t.get('compliant', 0) / persons:.0f}%" if persons else None
    pairs = [("Peringatan", t.get("warning", 0)), ("Alarm", t.get("alarm", 0))] if zone else \
            [("Izin masuk", t.get("granted", 0)), ("Ditolak", t.get("denied", 0))]
    return [{"label": k, "value": str(v)} for k, v in pairs] + [{"label": "Deteksi patuh", "value": rate}]
