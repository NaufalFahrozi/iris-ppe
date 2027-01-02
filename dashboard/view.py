"""Mengubah isi Store menjadi data siap gambar untuk layar gerbang dan zona (ui/live.js).

Semua kalimat dan keputusan tampilan dibuat di sini, bukan di JavaScript, supaya bisa diuji tanpa browser
(test_view.py). Aturan yang dijaga:
  - Papan putusan mengikuti state yang DILAPORKAN ESP32, bukan dari prediksi model.
  - Data kamera/model yang sudah lama tidak ditampilkan sebagai data langsung.
  - Tidak ada angka pengganti: yang tidak ada dikirim sebagai None dan digambar "belum ada data".
"""

import json
import math
import re
import time
from functools import lru_cache
from pathlib import Path

from rules import (DARK, DEVICE_EVENTS, EVENT_LABEL, STATE_VIEW, ZONE_ALARM_S, ZONE_EMPTY_S, ZONE_WARN_S,
                   missing_text)
from store import STATUS_STALE_S, number

METRICS_JSON = Path(__file__).resolve().parents[1] / "docs" / "assets" / "classifier" / "metrics.json"

HEARTBEAT_STALE_S = 5   # lebih awal dari batas FAULT di ESP32
DETECTION_STALE_S = 3   # detection normalnya datang ±5 kali per detik
EXPLAIN_STALE_S = 3
CONNECT_S = 10          # selama ini sejak dashboard dibuka, sambungan yang belum ada dianggap masih dicari
MAX_RECENT = 5
EVENT_TONE = {"granted": "ok", "denied": "stop", "warning": "warn", "alarm": "stop", "cleared": "idle", "fault": "fault",
              "recovered": "ok", "offline": "off", "online": "ok"}

CLASS_LABEL = {"PATUH": "Lengkap", "TANPA_HELM": "Tanpa helm", "TANPA_ROMPI": "Tanpa rompi", "TANPA_APD": "Tanpa helm dan rompi",
               "KOSONG": "Kosong"}
MODEL_LABEL = {"logistic_regression": "Logistic Regression", "random_forest": "Random Forest",
               "decision_tree": "Decision Tree", "rule": "Aturan geometri", "sim": "Peluang buatan simulasi"}
DOUBT_S = 10  # ditolak selama ini: tawarkan kemungkinan kameranya salah lihat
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
    """metrics.json hasil training, dibaca ulang kalau file-nya berubah. {} kalau tidak ada."""
    try:
        return _read_metrics(str(path), path.stat().st_mtime)
    except OSError:
        return {}


AWAY = (None, "OFFLINE", "MOVED")  # tidak ada alat yang sedang bekerja di titik ini


def is_sim(snap: dict, node: str) -> bool:
    """True kalau datanya buatan: mode simulasi dashboard, atau sim_publisher.py di jalur live."""
    hb, pred = snap["heartbeat"] or {}, snap["latest_prediction"].get(node) or {}
    return hb.get("source") == "sim" or pred.get("model") == "sim"


def node_state(snap: dict, node: str, now: float) -> str | None:
    """State yang dilaporkan ESP32, "OFFLINE" kalau statusnya basi, None kalau belum pernah ada status.

    Broker terputus sama dengan tidak tahu: status terakhir tidak boleh terus tampil seolah masih berlaku."""
    s = snap["nodes"].get(node)
    if not s:
        return None
    if snap.get("broker") is False:
        return "OFFLINE"
    if s.get("state") == "MOVED":  # kabar terakhir titik ini; tetap berlaku sampai alatnya kembali
        return "MOVED"
    return str(s.get("state", "OFFLINE")) if now - s["_rx"] <= STATUS_STALE_S else "OFFLINE"


def movable(snap, node, now) -> tuple[str, str] | None:
    """(alat, titik asalnya) yang bisa dipindah ke `node`, kalau di sini sedang tidak ada alat yang bekerja."""
    if node_state(snap, node, now) not in AWAY:
        return None
    for other, status in snap["nodes"].items():
        board = status.get("board") or ""
        # Nama alat dipakai sebagai topic, dan statusnya datang dari broker publik
        if other != node and re.fullmatch(r"[\w-]{1,24}", board) and node_state(snap, other, now) not in AWAY:
            return board, other
    return None


def state_since(snap, node, state, now) -> float | None:
    """Kapan state yang sekarang mulai terlihat. Untuk OFFLINE: kabar terakhir dari alatnya."""
    last = next((s for s in reversed(snap["states"]) if s[1] == node), None)
    if last is None or state is None:
        return None
    return last[0] if last[2] == state else last[3] if state == "OFFLINE" else None


def camera_live(snap, node, now) -> bool:
    return now - snap["latest_persons"].get(node, (0, []))[0] <= DETECTION_STALE_S


def camera_trusted(snap, node, now) -> bool:
    """False kalau ESP32 bilang aman tapi gambarnya tidak sampai ke sini. Alat di mode uji memang bekerja tanpa kamera,
    dan tepat sesudah dashboard dibuka gambar pertama belum sempat datang."""
    if node in snap["latest_persons"]:
        return camera_live(snap, node, now)
    return now - snap["started"] <= DETECTION_STALE_S or (snap["nodes"].get(node) or {}).get("source") == "test"


def violation_seconds(state, status, pred) -> float:
    """Lama pelanggaran zona. Dari detection lebih segar (±5 Hz) daripada status ESP32 (saat berubah / tiap 5 s), kecuali
    saat orangnya baru hilang: detection sudah kembali ke 0 sedangkan ESP32 masih menahan alarmnya."""
    gone = pred and pred["cls"] in ("KOSONG", "PATUH") and state in ("WARNING", "ALARM")
    return number(pred.get("violation_s") if pred and not gone else status.get("violation_s")) or 0.0


def is_dark(snap, node, now) -> bool:
    light = snap["latest_brightness"].get(node)
    held = (snap["nodes"].get(node) or {}).get("dark") is True  # batas di server bisa diatur sendiri (--min-light)
    return bool(light and now - light[0] <= DETECTION_STALE_S and (light[1] < DARK or held))


def vision_on(snap: dict, now: float) -> bool:
    hb = snap["heartbeat"]
    return hb is not None and now - hb["_rx"] <= HEARTBEAT_STALE_S


def fps(snap: dict, node: str, now: float) -> float | None:
    """FPS kamera titik ini. Vision versi lama tidak menyebut titiknya, jadi dipakai heartbeat terakhir."""
    if not vision_on(snap, now):
        return None
    known = snap.get("latest_fps") or {}
    if not known:
        return number(snap["heartbeat"].get("fps"))
    at, value = known.get(node, (0, None))
    return value if now - at <= HEARTBEAT_STALE_S else None


def vision_chip(snap: dict, node: str | None, now: float) -> tuple[str, str, str]:
    """(tulisan, jenis, keterangan). Heartbeat dipakai bersama semua proses vision, jadi di halaman sebuah node yang
    menentukan adalah detection node itu."""
    if not vision_on(snap, now):
        return "Server vision mati", "bad", ""
    if node and now - snap["latest_persons"].get(node, (0, []))[0] > HEARTBEAT_STALE_S:
        return "Kamera tidak mengirim", "bad", "Heartbeat yang masuk berasal dari vision untuk titik lain"
    fps = number(snap["heartbeat"].get("fps"))
    return "Vision" if fps is None else f"Vision {fps:.0f} FPS", "ok", "Heartbeat server vision masuk"


def build(snap: dict, node: str, now: float, *, preview_ports=(), metrics: dict | None = None,
          camera_input: dict | None = None) -> dict:
    """`camera_input`: keadaan kamera yang dinyalakan dari dashboard ini (inputs.py), None kalau tidak diketahui."""
    zone = not node.startswith("gate")
    status = snap["nodes"].get(node) or {}
    state = node_state(snap, node, now)
    seen_at, persons = snap["latest_persons"].get(node, (0, []))
    live = camera_live(snap, node, now)
    pred = snap["latest_prediction"].get(node)
    if not live:
        persons = []
    if not pred or now - pred["_rx"] > DETECTION_STALE_S:
        pred = None
    explain = snap["latest_explain"].get(node)
    if not explain or now - explain["_rx"] > EXPLAIN_STALE_S or not persons:
        explain = None

    light, dark = snap["latest_brightness"].get(node), is_dark(snap, node, now)
    spots = _spots(persons)
    violation = violation_seconds(state, status, pred)
    since = state_since(snap, node, state, now)
    held = max(0.0, now - since) if since else 0.0
    return {
        "tick": now, "node": node, "mode": "zone" if zone else "gate", "sim": is_sim(snap, node),
        "board": _board(zone, state, status, persons, violation, vision_chip(snap, node, now)[1] == "ok", spots,
                        since, now, dark, camera_trusted(snap, node, now), snap.get("broker") is not False, camera_input),
        "people": spots, "recent": recent(snap["recent"], node, state),
        "since": time.strftime("%H.%M", time.localtime(snap["started"])),
        "dark": dark, "timer": _timer(state, violation, held),
        "gate": {"position": status.get("gate") if state not in AWAY else None},
        "moved": state == "MOVED", "can_move": movable(snap, node, now) is not None,
        "zone": {"warn": ZONE_WARN_S, "alarm": ZONE_ALARM_S, "seconds": violation, "early": _early_alarm(state, violation, held),
                 "known": state not in (*AWAY, "FAULT")},
        "doubt": "Belum pasti" if dark else None,  # pengganti "Lengkap" di atas orangnya
        "camera": _camera(persons, live, light, now, list(preview_ports)),
        "explain": _explain(explain, spots, pred),
        "model": _model(pred, explain, metrics or {}),
        "device": _device(zone, node, state, status, now, is_sim(snap, node), pred),
    }


# ---------- Papan putusan ----------
def _board(zone, state, status, persons, violation, vision, spots=(), since=None, now=0.0, dark=False, camera_live=True, broker=True,
           camera_input=None):
    missing = status.get("missing") or []
    item = missing_text(missing)
    count = status.get("person_count") or 0
    cls = str(status.get("cls") or "").upper()
    ppe = _ppe(state, missing, count)
    where, need = _point_out(spots, missing)
    tone = STATE_VIEW.get(state, ("off", ""))[0] if state else "none"
    held = max(0.0, now - since) if since else 0.0
    from_when = f" sejak pukul {time.strftime('%H.%M', time.localtime(since))}" if since else ""
    box = "Alat zona" if zone else "Alat gerbang"

    def board(title, reason, detail="", tone=tone):
        return {"tone": tone, "title": title, "reason": reason, "detail": detail, "ppe": ppe,
                "can_reset": state in ("DENIED", "ALARM")}

    if state is None:
        return board("Belum ada data", f"{box} belum mengirim kabar",
                     "Nyalakan alat dan kameranya, atau pilih Simulasi di menu kanan atas.")
    if state == "MOVED":
        here, there = ("zona", "gerbang") if zone else ("gerbang", "zona")
        return board(f"{here.capitalize()} tidak aktif", f"Alatnya sedang dipakai di {there}", "Satu alat hanya bisa menjaga satu titik.")
    if state == "OFFLINE":
        return board("Zona tidak terpantau" if zone else "Palang tidak terpantau",
                     "Awasi zona langsung" if zone else "Tahan antrean, jangan tinggalkan palang",
                     f"{box} terputus{from_when}. Hubungi pengawas K3 untuk mengecek listrik dan WiFi-nya." if broker else
                     f"Laptop ini tidak menerima kabar{from_when}. Cek internet atau WiFi laptop.")
    if state == "FAULT":
        cut = f"Gambar hilang{from_when}. " if from_when else ""
        effect = "Alarm zona tidak bekerja" if zone else "Palang tertutup"
        if vision:
            return board("Data terputus", f"{effect}{from_when}", f"Kamera hidup, tapi datanya tidak sampai ke {box.lower()}. Cek internet.")
        effect = "Awasi zona, alarmnya tidak bekerja" if zone else "Tahan antrean, palang tertutup"
        source = camera_input or {}
        if source.get("state") == "menyiapkan":
            return board("Kamera disiapkan", effect, source["text"] if source["text"].endswith(".") else f"{source['text']}.")
        todo = {None: "Cek kabel webcam dan program IRIS vision di laptop.", "nyala": "Cek kabel webcam.",
                "mati": "Nyalakan kameranya lewat Kamera dan data di kanan atas."}.get(source.get("state")) or source["text"]
        return board("Kamera mati", effect, f"{cut}{todo} Belum kembali? Hubungi pengawas K3.")

    blind = "Gambar kamera terhenti"  # beberapa detik sebelum ESP32 menyatakan FAULT
    if not camera_live and state == "IDLE":
        return board("Tunggu sebentar", blind, "Palang belum dibuka sampai gambar kembali.", tone="warn")
    if not camera_live and state == "DENIED":
        return board("Gerbang terkunci", blind, "Palang tetap tertutup sampai gambar kembali.")
    if not camera_live and state == "NORMAL":
        return board("Zona tidak terlihat", blind, "Awasi zona langsung sampai gambar kembali.", tone="warn")

    if state == "GRANTED":
        if not camera_live:
            return board("Cek langsung", f"Palang terbuka, {blind.lower()}",
                         "Hanya yang helm dan rompinya lengkap boleh lewat. Palang tidak menunggu orang di bawahnya.", tone="warn")
        if dark:
            # judulnya sengaja lain dari izin biasa: di sini petugas yang memeriksa, bukan menyuruh lewat
            return board("Cek langsung", "Palang terbuka, gambar gelap",
                         "Tahan orangnya, cek sendiri helm dan rompinya, lalu nyalakan lampu. Palang terbuka lagi kalau APD terbaca lengkap.", tone="warn")
        return board("Gerbang terbuka", "Helm dan rompi dipakai" if count <= 1 else
                     f"{_everyone(count)} memakai helm dan rompi", "Persilakan lewat. Palang menutup sendiri setelah orangnya pergi.")
    if state == "DENIED":
        if dark and where:
            return board("Gerbang terkunci", where, f"Minta {_who(spots)} {need}. Sudah dipakai? Gambarnya gelap, jadi nyalakan lampu dulu.")
        if held >= DOUBT_S and where:  # kamera bisa salah, jadi petugas diberi langkah berikutnya
            return board("Gerbang terkunci", where, f"Minta {_who(spots)} {need}. Sudah dipakai? Hadapkan ke kamera. Masih ditolak? Hubungi pengawas K3.")
        if where:
            return board("Gerbang terkunci", where, f"Minta {_who(spots)} {need}. Palang terbuka sendiri setelah semua lengkap.")
        bad = sum(1 for p in persons if not (p.get("helmet") and p.get("vest")))
        return board("Gerbang terkunci", f"{item} tidak dipakai" if item else f"Kelas tidak dikenal: {cls or '-'}",
                     f"{bad} dari {len(persons)} orang belum lengkap. Palang menunggu semuanya lengkap."
                     if len(persons) > 1 and bad else "Palang terbuka setelah helm dan rompi dipakai.")
    if state == "IDLE":
        if status.get("held") == "dark":
            return board("Palang ditahan", "Terlalu gelap, kamera bisa tidak melihat orang",
                         "Nyalakan lampu gerbang. Palang baru bisa terbuka setelah gambarnya cukup terang.", tone="warn")
        if status.get("held"):
            return board("Tunggu sebentar", "Data kamera tersendat" if status["held"] == "data" else
                         "Memeriksa orang yang baru datang", "Palang belum dibuka sampai hasilnya pasti.")
        if cls == "PATUH" and dark:
            return board("Palang ditutup lagi", "Gambar gelap, lihat sendiri helm dan rompinya",
                         "Nyalakan lampu gerbang. Palang terbuka lagi sebentar lagi kalau orangnya masih di sini.", tone="warn")
        if cls == "PATUH":
            return board("Palang ditutup lagi", "Helm dan rompi lengkap", "Terbuka lagi sebentar lagi kalau orangnya masih di sini.")
        if dark:
            return board("Gerbang siap", "Gambar gelap, nyalakan lampu", "Kamera bisa tidak melihat orang yang datang.", tone="warn")
        return board("Gerbang siap", "Belum ada orang di depan kamera", "Palang akan terbuka kalau helm dan rompi dipakai.")

    if state == "NORMAL":
        if dark:
            return board("Zona gelap", "Pelanggaran bisa tidak terlihat kamera", "Nyalakan lampu atau awasi zona langsung.", tone="warn")
        if item:
            return board("Zona aman", f"{item} baru saja tidak terlihat",
                         f"Di bawah {ZONE_WARN_S:.0f} detik belum dihitung pelanggaran.")
        return board("Zona aman", "Tidak ada orang di zona" if not count else "Helm dan rompi dipakai" if count == 1
                     else f"{_everyone(count)} memakai helm dan rompi")
    if cls == "KOSONG" and state in ("WARNING", "ALARM"):  # masa tunggu ZONE_EMPTY_HOLD_MS di firmware
        return board("Peringatan" if state == "WARNING" else "Alarm", "Orangnya baru saja hilang dari kamera",
                     f"Berhenti sendiri kalau zona tetap kosong {ZONE_EMPTY_S:.0f} detik.")
    if cls == "PATUH" and state in ("WARNING", "ALARM"):  # sama, tapi masih ada orang lain yang lengkap
        return board("Peringatan" if state == "WARNING" else "Alarm", "Pelanggarnya baru saja hilang dari kamera",
                     f"Berhenti sendiri kalau tidak terlihat lagi selama {ZONE_EMPTY_S:.0f} detik.")
    worn = where or (f"{item} tidak dipakai" if item else f"Kelas tidak dikenal: {cls or '-'}")
    call = f"Hubungi pengawas zona. Orangnya keluar dulu, lalu {need}." if where else "Hubungi pengawas zona."
    if state == "WARNING":
        return board("Peringatan", worn, call)
    if state == "ALARM":
        return board("Alarm", worn, call)
    return board(state.capitalize(), "State ini belum dikenal dashboard")


def _early_alarm(state, violation, held) -> int | None:
    """Detik alarm menyala kalau lebih cepat dari ZONE_ALARM_S. Itu terjadi kalau helm dan rompi sama-sama tidak ada."""
    at = violation - held
    return max(1, round(at)) if state == "ALARM" and 0 <= at < ZONE_ALARM_S - 1 else None


def _who(spots) -> str:
    return "mereka" if sum(1 for s in spots if s["lack"]) > 1 else "ia"


def _timer(state, violation, held) -> dict | None:
    """Satu-satunya angka waktu di papan: berapa lama lagi alarm, atau sudah berapa lama."""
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
    return [f"nomor {i} dari kiri" for i in range(1, count + 1)]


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
    # "di kiri gambar", karena kiri petugas bisa berbeda dari kiri kamera
    who[0] = f"{bad[0]['side']} gambar {_lack_text(bad[0]['lack']).lower()}"
    return ("Orang di " if len(bad) == 1 else "Di ") + ", di ".join(who), need


def event_text(event) -> str:
    """APD yang kurang di sebuah event. ESP32 hanya mengirim gabungannya, jadi kalau orangnya banyak itu disebut."""
    missing, count = event.get("missing") or [], event.get("person_count") or 0
    if event.get("dark"):
        return "Gambar gelap"
    if event.get("type") == "cleared":  # ESP32 tidak membedakan keduanya
        return "Lengkap atau sudah pergi"
    if not missing or event.get("type") in DEVICE_EVENTS:  # gangguan alat bukan salah orang di depan kamera
        return ""
    return _lack_text(missing) + (f", {count:.0f} orang di area" if count > 1 else "")


def recent(events, node, state=None, limit=MAX_RECENT) -> list[dict]:
    """Event terbaru sebuah node, yang paling baru di depan.

    ESP32 hanya mencatat awal sebuah pelanggaran. Selama belum selesai, orangnya bisa berganti, jadi isinya tidak disebut
    di sini supaya tidak berbeda dari papan putusan."""
    mine = [e for e in events if e["node"] == node][:limit]
    out = [{"time": f"{time.strftime('%H.%M.%S', time.localtime(e['_rx']))}", "tone": "warn" if e.get("dark") else EVENT_TONE.get(e["type"], "off"),
             "label": EVENT_LABEL.get(e["type"], e["type"]), "what": event_text(e)} for e in mine]
    if mine and state in ("DENIED", "WARNING", "ALARM") and mine[0]["type"] == state.lower():
        out[0]["what"] = "Masih berlangsung"
    return out


def health(snap, node, now, broker=None, camera_input=None) -> dict:
    """Satu kalimat: bisa dipercaya atau tidak layar ini. `broker` None berarti simulasi, tanpa broker.

    Sebab yang paling hulu disebut lebih dulu: tanpa broker, kabar kamera dan ESP32 juga tidak sampai."""
    waiting = now - snap["started"] < CONNECT_S
    box = "alat gerbang" if node.startswith("gate") else "alat zona"
    if broker is False:
        return {"tone": "wait", "text": "Menyambung ke broker"} if waiting else \
            {"tone": "bad", "text": "Broker terputus, cek internet"}
    camera = vision_chip(snap, node, now)[1] == "ok"
    state = node_state(snap, node, now)
    if state == "MOVED":
        return {"tone": "ok", "text": f"Alat dipakai di {'zona' if node.startswith('gate') else 'gerbang'}"}
    board = state not in AWAY
    if board and (camera_input or {}).get("state") == "menyiapkan":  # data kamera lama masih segar beberapa detik
        return {"tone": "wait", "text": "Kamera sedang disiapkan"}
    if camera and board:
        if state == "FAULT":
            return {"tone": "bad", "text": f"Data kamera tidak sampai ke {box}"}
        return {"tone": "ok", "text": "Kamera dan alat tersambung"}
    if waiting and state is None:
        return {"tone": "wait", "text": f"Menunggu kamera dan {box}"}
    lost = [n for n in snap["nodes"] if node_state(snap, n, now) == "OFFLINE"]
    if len(lost) > 1 and node in lost:
        return {"tone": "bad", "text": f"{'' if camera else 'Kamera dan '}{len(lost)} alat terputus"}
    return {"tone": "bad", "text": f"{box.capitalize()} terputus" if camera else "Kamera mati, alat tersambung" if board else
            f"Kamera dan {box} terputus"}


def _ppe(state, missing, count):
    """Helm/rompi orang terburuk menurut ESP32: "ok", "missing", atau "unknown"."""
    if state in (*AWAY, "FAULT") or not count:
        return {"helmet": "unknown", "vest": "unknown"}
    return {k: "missing" if k in missing else "ok" for k in ("helmet", "vest")}


# ---------- Rincian: kamera, model, kotak ----------
def _camera(persons, live, light, now, ports):
    return {"live": live, "count": len(persons),
            "light": f"{light[1] * 100:.0f}%" if live and light and now - light[0] <= DETECTION_STALE_S else None,
            "ports": ports}


def _name(side) -> str:
    return "Orang di area" if not side else f"Orang {side}" if side.startswith("nomor") else f"Orang di {side}"


def _reason_text(label, seen) -> str:
    name = label[:1].upper() + label[1:]
    return name if seen is None else f"{name} terlihat, yakin {100 * seen:.0f}%" if seen > 0 else f"{name} tidak terlihat"


def _explain(explain, spots, pred):
    out = {"rows": [], "for": "", "who": "", "note": ""}
    if explain:
        who = _name(next((s["side"] for s in spots if s["id"] == explain["track"]), "") if len(spots) > 1 else "")
        out["for"] = f"{who}: {_in_sentence(explain['cls'])}"
        if len(spots) > 1 and pred and pred["cls"] == explain["cls"]:
            out["who"] = who  # orang yang kelasnya disebut besar-besar di atas peluang
        rows = explain["top"]
        most = max(abs(r["contrib"]) for r in rows)  # yang sumbangannya nyaris nol bukan alasan
        out["rows"] = [{"say": _reason_text(r["label"], r["value"]), "pro": r["contrib"] > 0} for r in rows if abs(r["contrib"]) > most / 10]
    elif not pred:
        out["note"] = "Belum ada data dari kamera."
    elif not spots:
        out["note"] = "Tidak ada orang, jadi tidak ada yang dinilai."
    else:
        out["note"] = "Alasannya belum dikirim server vision."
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
        score = f"F1 {chosen['f1_macro']:.2f} di test set".replace(".", ",")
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


def _device(zone, node, state, status, now, sim=False, pred=None):
    """Output alat menurut tabel state di docs/design.md 4.1-4.2. ESP32 hanya melaporkan state, palang, dan kelas."""
    if state in AWAY:
        age = now - status["_rx"] if "_rx" in status else None
        return {"known": False, "age": None if age is None or age > 3000 else f"Status terakhir {age:.0f} detik lalu"}
    leds = {"GRANTED": "green", "NORMAL": "green", "WARNING": "yellow", "FAULT": "yellow", "DENIED": "red",
            "ALARM": "red"}
    buzzer = {"GRANTED": "Satu bip", "ALARM": "Bip cepat terus",
              "DENIED": {"TANPA_HELM": "2 bip, jeda", "TANPA_ROMPI": "3 bip, jeda"}.get(str(status.get("cls") or "").upper(), "Bip panjang")}
    conf = status.get("conf")
    received = class_label(str(status.get("cls") or "").upper())
    return {"known": True, "state": state, "led": None if state == "NORMAL" and status.get("dark") is True else leds.get(state), "blink": state == "FAULT",
            "buzzer": buzzer.get(state, "Diam"),
            "servo": None if zone else ("Terbuka 90°" if status.get("gate") == "open" else "Tertutup 0°"),
            "oled": oled_lines(node, state, _on_device(status, pred), sim), "test": status.get("source") == "test",
            "received": f"{received} {conf * 100:.0f}%" if received and isinstance(conf, (int, float)) and
            received != "Kosong" else received}


def _on_device(status, pred) -> dict:
    """ESP32 menggambar ulang OLED dari prediksi terbaru, sedangkan statusnya baru dikirim saat berubah atau tiap 5 detik."""
    same = pred and pred["conf"] is not None and pred["cls"] == str(status.get("cls") or "").upper()
    return {**status, "conf": pred["conf"]} if same else status


def oled_lines(node, state, status, sim=False) -> list[str]:
    """Isi OLED menurut drawDisplay() di firmware/src/display.cpp: [header, judul, baris 1, baris 2]."""
    missing, cls, conf = status.get("missing") or [], str(status.get("cls") or ""), status.get("conf")
    item = " + ".join(n for k, n in (("helmet", "HELM"), ("vest", "ROMPI")) if k in missing) or f"kelas {cls}"
    ml = {"ml": "ML", "rule": "RULE", "test": "TEST"}.get(status.get("driver"), "ML")
    pred = f"{ml} {cls}" + (f" {conf * 100:.0f}%" if isinstance(conf, (int, float)) else "") if cls else ""
    held = "Orang tidak terlihat" if cls.lower() == "kosong" else f"{item} {float(status.get('violation_s') or 0):.0f}s"
    title, line1, line2 = {
        "FAULT": ("OFFLINE", "Vision tidak aktif",
                  "Gerbang terkunci" if node.startswith("gate") else "Monitoring berhenti"),
        "IDLE": ("TUNGGU", *{"data": ("Data tersendat", ""), "dark": ("Gambar gelap", "Nyalakan lampu")}.get(
            status.get("held"), ("Memeriksa orang", ""))) if status.get("held") else ("SIAP", "Silakan mendekat", ""),
        "GRANTED": ("MASUK", "APD lengkap", pred),
        "DENIED": ("DITOLAK", f"Kurang: {item}", pred),
        "NORMAL": ("GELAP", "Nyalakan lampu", pred) if status.get("dark") is True else
        ("AMAN", f"Orang: {status.get('person_count', 0)}", pred),
        "WARNING": ("AWAS", held, pred),
        "ALARM": ("ALARM!", held, pred),
    }.get(state, (state, "", ""))
    return [f"IRIS {node} [{'SIM' if sim else 'TEST' if status.get('source') == 'test' else 'LIVE'}] *", title, line1, line2]


def summary(snap, node, now) -> dict:
    """Satu baris keadaan node lain, supaya pelanggaran di sana tetap terlihat dari halaman ini."""
    state = node_state(snap, node, now)
    tone, label = STATE_VIEW.get(state, ("off", "Belum ada data" if state is None else state))
    item = missing_text((snap["nodes"].get(node) or {}).get("missing"))
    if state == "MOVED":
        return {"tone": tone, "label": label, "reason": ""}
    if tone in ("ok", "idle") and not camera_trusted(snap, node, now):
        tone, label = "warn", "Gambar terhenti"
    elif tone in ("ok", "idle") and is_dark(snap, node, now):
        tone, label = "warn", "Gelap"
    return {"tone": tone, "label": label, "reason": f"{item} tidak dipakai" if item and tone in ("stop", "warn") else ""}
