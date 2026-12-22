"""Bandingkan pembaca kamera lama (bawaan Ultralytics) dan baru (camera.py) dengan webcam tiruan 30 FPS.

    .venv\\Scripts\\python vision/bench_camera.py --video datasets/videos/pexels-11798561.mp4

Webcam tiruan = file video yang frame-nya dilepas sesuai jam, seperti kamera asli. Yang diukur: FPS pemrosesan, dan
umur frame saat YOLO + tracking selesai. Eksposur sensor dan kabel USB tidak ikut terukur.
"""

import argparse
import statistics as st
import time

import cv2
import torch
from ultralytics import YOLO

from camera import LatestFrame

RealCapture = cv2.VideoCapture


class FakeWebcam:
    """Antarmuka cv2.VideoCapture; `dies_after` detik kemudian kamera seolah dicabut."""
    video, fps, dies_after = None, 30.0, None

    def __init__(self, *_):
        self.cap, self.n, self.t0, self.stamp = RealCapture(self.video), 0, time.perf_counter(), {}

    def isOpened(self):
        return True

    def get(self, prop):
        return {cv2.CAP_PROP_FPS: self.fps, cv2.CAP_PROP_FRAME_COUNT: 0}.get(prop, self.cap.get(prop))

    def grab(self):
        self.n += 1
        time.sleep(max(0, self.t0 + self.n / self.fps - time.perf_counter()))
        self.t = time.perf_counter()
        return not (self.dies_after and self.t - self.t0 > self.dies_after)

    def retrieve(self):
        if self.dies_after and self.t - self.t0 > self.dies_after:
            return False, None
        ok, im = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, im = self.cap.read()
        STAMPS[id(im)] = self.t
        return ok, im

    def read(self):
        return self.retrieve() if self.grab() else (False, None)

    def open(self, *_):
        return True

    def release(self):
        self.cap.release()


WARMUP_S = 2  # pemanasan GPU, tidak dihitung
STAMPS: dict[int, float] = {}
KW = dict(persist=True, tracker="bytetrack.yaml", conf=0.3, imgsz=640, verbose=False)


def old_reader(model, half):
    for res in model.track(0, stream=True, **({"quantize": 16} if half else {}), **KW):
        yield STAMPS.get(id(res.orig_img))


def new_reader(model, half):
    cam = LatestFrame(0)
    try:
        while True:
            item = cam.get()
            if item:
                model.track(item[0], **({"quantize": 16} if half else {}), **KW)
                yield item[1]
    finally:
        cam.close()


def measure(name, reader, weights, seconds, half):
    model, ages, times = YOLO(weights), [], []
    warm = None
    for t_cap in reader(model, half):
        now = time.perf_counter()
        warm = warm or now
        if now - warm > WARMUP_S:
            times.append(now)
            if t_cap:
                ages.append((now - t_cap) * 1000)
        if now - warm > WARMUP_S + seconds:
            break
    ages.sort()
    fps = (len(times) - 1) / (times[-1] - times[0])
    print(f"| {name} | {fps:.1f} | {st.median(ages):.0f} ms | {ages[int(.9 * len(ages))]:.0f} ms | {len(ages)} |", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--weights", default="models/iris-best.pt")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--seconds", type=float, default=8)
    args = ap.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA tidak aktif; hasil di CPU tidak mewakili demo.")
    FakeWebcam.video, FakeWebcam.fps = args.video, args.fps
    cv2.VideoCapture = FakeWebcam
    print("| Pembaca | FPS | Umur frame median | p90 | Frame |\n|---|---|---|---|---|")
    for name, reader, half in [("lama", old_reader, False), ("baru", new_reader, False), ("baru + FP16", new_reader, True),
                               ("lama (ulang)", old_reader, False)]:
        measure(name, reader, args.weights, args.seconds, half)


if __name__ == "__main__":
    main()
