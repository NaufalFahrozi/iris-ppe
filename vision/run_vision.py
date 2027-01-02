"""Server vision IRIS: kamera/video -> YOLO26 + tracking -> aturan kepatuhan -> MQTT (detection + heartbeat).

Contoh (dari root repo):
    # gerbang, webcam bernama JETE-W7 (daftar nama: vision/cameras.py), ROI setengah bawah frame, tampilkan jendela
    .venv\\Scripts\\python vision/run_vision.py --source JETE-W7 --node gate1 --roi "0,0.4;1,0.4;1,1;0,1" --show
    # zona, file video
    .venv\\Scripts\\python vision/run_vision.py --source rekaman.mp4 --node zoneA --show

Stage 3: keputusan patuh/tidak per orang dibuat classifier scikit-learn (models/ppe-clf.joblib) dari fitur deteksi YOLO.
Jika file model belum ada, otomatis memakai aturan geometri compliance.py (model = "rule").
Brightness frame kamera (frame_brightness, 0..1) ikut dikirim dan direkam sebagai data kondisi cahaya; IRIS tidak
memakai sensor cahaya terpisah.
    # rekam dataset berlabel (lihat docs/panduan-rekam-dataset.md); tombol 1-4 ganti label, 0 jeda
    .venv\\Scripts\\python vision/run_vision.py --source 0 --node gate1 --show --log-csv data/ppe-clf/raw/sesi01.csv

Privasi: tidak ada face recognition dan tidak ada video yang disimpan; hanya angka/status yang dikirim.
"""

import argparse
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

import cameras
import iris_mqtt
from camera import LatestFrame, shown_source, webcam_opener
from compliance import HEAD, HELMET, PERSON, VEST, Box, ComplianceTracker, LostViolators, assign_ppe, in_roi
from explain import ExplainPublisher
from features import CLASSES, MIN_LIGHT, DarkGuard, cls_from_ppe, frame_brightness, helmet_is_bright, person_features, ppe_from_cls
from helmet_type import DEFAULT_FILE as HELMET_TYPE, HelmetType
from latency import TraceLog
from ppe_classifier import DEFAULT_MODEL, DatasetLogger, PpeClassifier, ProbSmoother, node_prediction
from preview_server import open_preview
from record_plan import RecordPlan

DEFAULT_WEIGHTS = Path(__file__).resolve().parents[1] / "models" / "iris-best.pt"
OWN_FRAMES = Path(__file__).resolve().parents[1] / "datasets" / "iris-sendiri"
MIN_PUBLISH_GAP_S = 0.05  # perubahan kelas dikirim saat itu juga, tapi tidak lebih rapat dari ini
QUIET_S = 5.0  # kamera tidak memberi gambar maupun error selama ini = dilaporkan hilang ke dashboard


def parse_roi(text: str | None):
    if not text:
        return None
    return [tuple(map(float, p.split(","))) for p in text.split(";")]


LABEL_KEYS = {ord(str(i + 1)): c for i, c in enumerate(CLASSES)}  # tombol 1-4 -> label, 0 -> jeda


def draw(frame, persons, states, inside, roi, fps, rec=None, light=None, items=()):
    h, w = frame.shape[:2]
    for name, box, color in items:  # kotak helm/rompi tipis: cek cepat apakah YOLO mengenali APD yang dipakai
        cv2.rectangle(frame, (int(box.x1), int(box.y1)), (int(box.x2), int(box.y2)), color, 1)
        cv2.putText(frame, name, (int(box.x1), int(box.y2) + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
    if roi:
        pts = [(int(x * w), int(y * h)) for x, y in roi]
        cv2.polylines(frame, [np.array(pts, dtype=np.int32)], True, (255, 200, 0), 2)
    for (tid, box), st, ok_roi in zip(persons, states, inside):
        if not ok_roi:
            color = (150, 150, 150)
        else:
            color = (0, 200, 0) if st["helmet"] and st["vest"] else (0, 0, 230)
        cv2.rectangle(frame, (int(box.x1), int(box.y1)), (int(box.x2), int(box.y2)), color, 2)
        label = f"#{tid} {st['cls']} {st['conf']:.2f}"
        if st["violation_s"]:
            label += f" {st['violation_s']:.0f}s"
        cv2.putText(frame, label, (int(box.x1), int(box.y1) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    head = f"IRIS {fps:.1f} FPS" + (f" | cahaya {light * 100:.0f}%" if light is not None else "")
    cv2.putText(frame, head, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    if rec is not None:
        text = f"REC {rec.label} seg {rec.segment} | {rec.rows} baris" if rec.label else f"JEDA | {rec.rows} baris"
        text += f" | orang {rec.person} [p ganti]" if rec.person else ""
        cv2.putText(frame, text + "  [1-4 label, 0 jeda]", (10, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 0, 255) if rec.label else (200, 200, 200), 2)
    return frame


def center_x(box, w) -> float:
    """Letak orang di gambar, 0 = tepi kiri, 1 = tepi kanan. Hanya untuk dashboard; ESP32 mengabaikannya."""
    return round(min(1.0, max(0.0, (box.x1 + box.x2) / 2 / w)), 2)


def preview_marks(persons, states, inside, w, h) -> list[dict]:
    """Kotak dan status orang di frame yang sama dengan gambar preview, supaya tandanya tidak tertinggal."""
    return [{"id": tid, "box": [round(v, 3) for v in (box.x1 / w, box.y1 / h, box.x2 / w, box.y2 / h)],
             "helmet": st["helmet"], "vest": st["vest"], "s": round(st["violation_s"], 1),
             "in": bool(ok), "wait": not (st["confirmed"] and st["settled"])}
            for (tid, box), st, ok in zip(persons, states, inside)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    ap.add_argument("--source", default="0", help="nama kamera (lihat vision/cameras.py), nomornya, path video/folder gambar, atau URL stream")
    ap.add_argument("--node", default="gate1", help="gate1 / zoneA (harus sama dengan firmware)")
    ap.add_argument("--roi", default=None, help='poligon ROI ternormalisasi, mis. "0,0.4;1,0.4;1,1;0,1" (gerbang)')
    ap.add_argument("--conf", type=float, default=0.4, help="threshold person")
    ap.add_argument("--conf-helmet", type=float, default=0.3)
    # threshold run 3: rompi = conf F1-optimal (0,42-0,45 di val/test); helm sengaja lebih rendah dari F1-optimal (0,4)
    # karena helm gelap di video uji confidence-nya 0,3-0,4 dan voting 1 s meredam deteksi palsu
    ap.add_argument("--conf-vest", type=float, default=0.4)
    ap.add_argument("--helmet-bright", type=float, default=0.7, help="helm harus seterang ini dibanding rata-rata gambar; 0 = mati")
    ap.add_argument("--helmet-type", type=Path, default=HELMET_TYPE,
                    help="pembeda helm proyek dan helm motor; jika file tidak ada, semua helm dihitung sebagai APD")
    ap.add_argument("--any-helmet", action="store_true", help="matikan pembeda itu (pembanding)")
    ap.add_argument("--min-light", type=float, default=MIN_LIGHT,
                    help="palang ditahan selama brightness gambar (0..1) di bawah ini; 0 = mati, palang mengikuti hasil kamera saja")
    ap.add_argument("--exposure", type=float, default=None,
                    help="kunci exposure webcam, mis. -5; default otomatis (lebih terang, tapi bisa turun ke 15 FPS di ruangan redup)")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--rate", type=float, default=5.0,
                    help="publish detection per detik selama kelas tidak berubah; perubahan kelas dikirim langsung")
    ap.add_argument("--trace", type=Path, default=None, help="catat waktu tiap tahap ke JSONL (lihat latency.py)")
    ap.add_argument("--show", action="store_true", help="tampilkan jendela anotasi (q = keluar)")
    ap.add_argument("--no-mqtt", action="store_true", help="uji lokal tanpa broker")
    ap.add_argument("--debug-dir", type=Path, default=None,
                    help="khusus pengujian: simpan frame beranotasi tiap --debug-every frame (jangan untuk kamera nyata)")
    ap.add_argument("--debug-every", type=int, default=30)
    ap.add_argument("--loop", type=int, default=1, help="khusus pengujian: putar file video N kali berturut-turut")
    ap.add_argument("--classifier", type=Path, default=DEFAULT_MODEL,
                    help="bundle classifier sklearn; jika file tidak ada, pakai aturan geometri")
    ap.add_argument("--no-classifier", action="store_true", help="paksa aturan geometri (pembanding)")
    ap.add_argument("--log-csv", type=Path, default=None, help="rekam fitur + label ke CSV (dataset classifier)")
    ap.add_argument("--label", choices=CLASSES, default=None, help="label awal rekaman (bisa diganti tombol 1-4)")
    ap.add_argument("--session", default=None, help="nama sesi rekaman (default: <node>-<tanggal-jam>)")
    ap.add_argument("--persons", default="", help="kode orang yang direkam bergiliran, mis. C,D,E (tombol p = ganti orang)")
    ap.add_argument("--plan", type=int, nargs="?", const=1, default=None, metavar="LANGKAH",
                    help="rekaman dipandu di layar: SPASI = mulai, label dan waktunya diatur sendiri; angka = mulai dari langkah itu")
    ap.add_argument("--save-frames", action="store_true",
                    help="saat merekam, simpan juga foto mentah 1 per detik ke datasets/iris-sendiri/ (tidak ikut git); minta izin orangnya")
    ap.add_argument("--log-rate", type=float, default=4.0, help="maks. baris per detik saat merekam")
    ap.add_argument("--preview-port", type=int, default=None,
                    help="tampilkan kamera di dashboard lewat 127.0.0.1:<port> (mis. 8765); default mati")
    ap.add_argument("--supervised", action="store_true",
                    help="dipakai dashboard: lapor keadaan kamera di stdout dan berhenti saat stdin ditutup")
    args = ap.parse_args()
    if args.plan and not (args.show and args.log_csv and args.persons and args.save_frames):
        ap.error("--plan butuh --show, --log-csv, --persons, dan --save-frames")
    boss = cameras.Supervised() if args.supervised else None
    source, is_camera = cameras.parse_source(args.source)  # dulu, supaya nama yang salah ketahuan sebelum model dimuat
    if not args.no_mqtt:
        iris_mqtt.claim_node(args.node)

    model = YOLO(args.weights)
    roi = parse_roi(args.roi)
    clf = None
    if not args.no_classifier and args.classifier.exists():
        clf = PpeClassifier(args.classifier)
    model_name = clf.name if clf else "rule"
    kind = HelmetType(args.helmet_type) if not args.any_helmet and args.helmet_type.exists() else None
    if not kind and not args.any_helmet:
        print(f"[VISION] {args.helmet_type.name} belum ada, helm motor ikut dihitung sebagai APD "
              "(buat dengan training/build_helmet_type.py)", flush=True)
    smoother = ProbSmoother()
    logger = None
    if args.log_csv:
        session = args.session or f"{args.node}-{datetime.now():%Y%m%d-%H%M%S}"
        logger = DatasetLogger(args.log_csv, session, args.node, args.label, rate_hz=args.log_rate,
                               frames_dir=OWN_FRAMES / session if args.save_frames else None)
    trace = TraceLog(args.trace) if args.trace else None
    replies = {iris_mqtt.topic(args.node, leaf): (lambda d, leaf=leaf: trace.write(leaf, **d))
               for leaf in ("trace", "status")} if trace else None
    client = None if args.no_mqtt else iris_mqtt.connect(f"vision-{args.node}", replies)
    det_topic = iris_mqtt.topic(args.node, "detection")
    explain = ExplainPublisher(clf, args.node)
    if logger and args.persons:
        logger.set_persons(args.persons.split(","))
    plan = RecordPlan(logger.persons, logger, args.plan) if args.plan else None
    tracker, lost, guard = ComplianceTracker(), LostViolators(), DarkGuard(args.min_light)
    preview = open_preview(args.node, args.preview_port)
    print(f"[VISION] weights={args.weights.name} source={shown_source(args.source)} node={args.node} roi={roi} "
          f"mqtt={'off' if client is None else iris_mqtt.HOST} classifier={model_name} jenis-helm={'on' if kind else 'off'}", flush=True)

    fps, last_pub, last_hb, last_log, frames = 0.0, 0.0, 0.0, time.time(), 0
    last_change = None  # keputusan terakhir yang dikirim
    summary: dict[int, dict] = {}  # status terakhir per track ID (ringkasan akhir)
    t_prev = time.time()
    # Model dijalankan dengan threshold terendah, lalu disaring per kelas (helm/rompi boleh lebih rendah dari person)
    min_conf = {PERSON: args.conf, HELMET: args.conf_helmet, VEST: args.conf_vest}
    track_args = dict(persist=True, tracker="bytetrack.yaml", conf=min(min_conf.values()), imgsz=args.imgsz, verbose=False)
    live = is_camera or "://" in source
    opener = webcam_opener(args.exposure, cv2.VideoCapture if isinstance(source, int) else cameras.NamedCamera(source)) if is_camera else None
    camera = LatestFrame(source, opener) if live else None

    def frames_from_source():  # (hasil YOLO, waktu frame diambil)
        fed = time.monotonic()
        while live and not (boss and boss.stop.is_set()):
            item = camera.get()
            quiet = time.monotonic() - fed > QUIET_S  # driver bisa menggantung tanpa memberi error
            if boss and not item and (camera.problem or quiet):
                boss.report(camera.problem or "hilang")
            if item:  # tanpa frame baru: tidak ada heartbeat, ESP32 masuk FAULT sendiri
                result = model.track(item[0], **track_args)[0]
                if boss:  # sesudah dinilai: gambar pertama butuh beberapa detik, dan sebelum itu dashboard belum menerima data
                    boss.report("nyala")
                yield result, item[1]
                fed = time.monotonic()
            elif args.show:  # jendela jangan berhenti di gambar terakhir, dan q harus tetap bisa dipakai
                cv2.imshow("IRIS vision", cv2.putText(np.zeros((240, 640, 3), np.uint8), "Kamera tidak memberi gambar",
                                                      (60, 130), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 200, 255), 2))
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    return
        if live:
            return
        for _ in range(max(1, args.loop)):
            for r in model.track(source, stream=True, **track_args):
                yield r, time.perf_counter()

    for res, t_capture in frames_from_source():
        now = time.time()
        fps = 0.9 * fps + 0.1 * (1 / max(now - t_prev, 1e-6)) if fps else 1 / max(now - t_prev, 1e-6)
        t_prev = now
        frames += 1
        h, w = res.orig_shape

        boxes = res.boxes
        cls = boxes.cls.int().tolist()
        xyxy = boxes.xyxy.tolist()
        confs = boxes.conf.tolist()
        ids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(cls)

        persons = [(tid if tid is not None else -(i + 1), Box(*b, c))
                   for i, (k, b, c, tid) in enumerate(zip(cls, xyxy, confs, ids)) if k == PERSON and c >= args.conf]
        gray = cv2.cvtColor(res.orig_img, cv2.COLOR_BGR2GRAY)
        helmets = [Box(*b, c) for k, b, c in zip(cls, xyxy, confs) if k == HELMET and c >= args.conf_helmet]
        helmets = [b for b in helmets if helmet_is_bright(gray, b, args.helmet_bright)]
        helmets, other_helmets = kind.keep(res.orig_img, persons, helmets, now) if kind else (helmets, [])
        vests = [Box(*b, c) for k, b, c in zip(cls, xyxy, confs) if k == VEST and c >= args.conf_vest]
        heads = [Box(*b, c) for k, b, c in zip(cls, xyxy, confs) if k == HEAD and c >= args.conf]

        boxes_p = [p for _, p in persons]
        rule = assign_ppe(boxes_p, helmets, vests)  # aturan geometri: fallback + pembanding di dataset
        light = frame_brightness(gray)  # kondisi cahaya dari kamera itu sendiri
        feats = person_features(boxes_p, helmets, vests, heads, w, h, gray=gray)
        inside = [in_roi(p, roi, w, h) for p in boxes_p]
        if clf:  # keputusan dari classifier: probabilitas dihaluskan per track, lalu kelas -> helm/rompi
            raw = clf.predict_proba(feats)
            smoothed = [smoother.update(tid, pr, now) for (tid, _), pr in zip(persons, raw)]
            ppe = [dict(zip(("helmet", "vest"), ppe_from_cls(max(pr, key=pr.get)))) for pr in smoothed]
        else:
            raw, smoothed, ppe = None, [None] * len(persons), rule
        visible = {tid for tid, _ in persons}
        states = [tracker.update(tid, a["helmet"], a["vest"], now, box, visible) for (tid, box), a in zip(persons, ppe)]
        for st, pr in zip(states, smoothed):  # kelas final konsisten dengan helm/rompi hasil voting
            st["cls"] = cls_from_ppe(st["helmet"], st["vest"])
            st["conf"] = round(pr.get(st["cls"], 0.0), 3) if pr else 1.0
            st["probs"] = {k: round(v, 3) for k, v in pr.items()} if pr else None
        tracker.prune(now)
        smoother.prune(now)

        people = [{"id": tid, "x": center_x(box, w), "helmet": st["helmet"], "vest": st["vest"],
                   "violation_s": st["violation_s"], "cls": st["cls"], "conf": st["conf"], "probs": st["probs"]}
                  for (tid, box), st, ok in zip(persons, states, inside) if ok and st["confirmed"]]
        people += lost.update(people, visible, tracker.inherited(), now)
        prediction = node_prediction(people, model_name)  # memakai probs orang terburuk
        for p in people:
            p.pop("probs")  # probabilitas lengkap hanya dikirim di level node agar payload tetap kecil
        payload = iris_mqtt.detection_payload(people)
        payload["prediction"] = prediction
        payload["pending"] = sum(ok and not st["settled"] for st, ok in zip(states, inside))  # palang menunggu mereka dinilai
        payload["frame_brightness"] = light
        if guard.update(light, now):
            payload["dark"] = True  # orang bisa tidak terbaca sama sekali, jadi ESP32 menahan izin baru
        if plan:
            plan.step(now)
        if logger:
            logger.log(now, [(tid, f, r["helmet"], r["vest"])
                             for (tid, _), f, r, ok in zip(persons, feats, rule, inside) if ok], light)
            logger.save_frame(now, res.orig_img)

        ready, seq = time.perf_counter(), None
        change = prediction["cls"], payload["pending"] > 0, "dark" in payload  # yang mengubah keputusan palang dikirim segera
        gap = MIN_PUBLISH_GAP_S if change != last_change else 1 / args.rate
        if client and now - last_pub >= gap:
            if trace:
                seq = payload["seq"] = trace.next_seq()
            iris_mqtt.publish_json(client, det_topic, payload)
            last_pub, last_change = now, change
        if trace:
            raw_cls = [max(pr, key=pr.get) for pr in raw] if raw is not None else [cls_from_ppe(a["helmet"], a["vest"]) for a in rule]
            raw_cls = [{"cls": c, "conf": 1.0, "violation_s": 0.0, "probs": None} for c, ok in zip(raw_cls, inside) if ok]
            trace.write("frame", cap=t_capture, ready=ready, pub=time.perf_counter(), seq=seq,
                        cls=prediction["cls"], raw=node_prediction(raw_cls, "")["cls"])
        if client and now - last_hb >= 1:
            iris_mqtt.publish_json(client, iris_mqtt.HEARTBEAT_TOPIC, {"fps": round(fps, 1), "source": "vision", "node": args.node})
            last_hb = now
        explain.step(client, now, persons, feats, states, inside)
        if now - last_log >= 2:
            pred = payload["prediction"]
            print(f"[VISION] fps={fps:.1f} persons_roi={payload['person_count']} violators={payload['violators']} "
                  f"pred={pred['cls']} conf={pred['conf']:.2f} ({model_name}) cahaya={light:.2f}{' GELAP' if guard.dark else ''}", flush=True)
            last_log = now

        for (tid, _), st, ok in zip(persons, states, inside):
            if ok and tid >= 0:
                summary[tid] = st
        if preview is not None and preview.wants_frame():  # frame bersih; dashboard yang menggambar tandanya
            preview.update(res.orig_img, preview_marks(persons, states, inside, w, h))
        if args.show or (args.debug_dir and frames % args.debug_every == 0):
            items = [("helm", b, (0, 220, 255)) for b in helmets] + [("rompi", b, (255, 160, 0)) for b in vests]
            items += [("bukan helm proyek", b, (0, 0, 230)) for b in other_helmets]
            vis = draw(res.orig_img.copy(), persons, states, inside, roi, fps, None if plan else logger, light, items)
            if plan:
                vis = plan.draw(vis, now)
            if args.debug_dir and frames % args.debug_every == 0:
                args.debug_dir.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(args.debug_dir / f"frame_{frames:05d}.jpg"), vis)
            if args.show:
                cv2.imshow("IRIS vision", vis)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if plan:
                    plan.key(key, now)
                elif logger and key in LABEL_KEYS:
                    logger.set_label(LABEL_KEYS[key])
                elif logger and key == ord("0"):
                    logger.set_label(None)
                elif logger and key == ord("p"):
                    logger.next_person()

    if camera:
        camera.close()
    if trace:
        time.sleep(1.5)  # tunggu balasan terakhir
    if preview:
        preview.close()
    if client:
        client.loop_stop()
        client.disconnect()
    cv2.destroyAllWindows()
    if logger:
        logger.close()
    if trace:
        trace.close()
    print(f"[VISION] selesai, {frames} frame, fps akhir {fps:.1f}, {len(summary)} track orang", flush=True)
    for tid, st in sorted(summary.items()):
        print(f"[VISION]   #{tid}: {st['cls']} helmet={st['helmet']} vest={st['vest']} "
              f"violation_s={st['violation_s']}", flush=True)


if __name__ == "__main__":
    main()
