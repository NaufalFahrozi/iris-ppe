"""Membedakan helm proyek dari helm motor, sepeda, dan sejenisnya.

YOLO hanya dilatih menemukan "helm", jadi helm motor pun dihitung sebagai APD (docs/testing-log.md, N9). Di sini tiap helm
yang ditemukan dipotong lalu dibandingkan CLIP ViT-B/32 dengan dua kelompok kalimat: helm proyek dan helm motor. Tidak ada
training sendiri; filenya dibuat training/build_helmet_type.py.

Yang dianggap bukan helm proyek dibuang sebelum dinilai, jadi orangnya terbaca tanpa helm.
"""

from collections import defaultdict, deque
from pathlib import Path

import cv2
import numpy as np

from compliance import Box
from features import _assign

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "models" / "helmet-type.pt"
# Dari 1.773 helm di empat dataset publik, bukan dari rekaman tim: 5% di antaranya di bawah nilai ini, dan sebagian memang
# helm motor, sepeda, atau pemadam yang dilabeli "helm". Hasil ujinya di docs/testing-log.md
MIN_SCORE = 0.6
WINDOW_S = 1.0  # dirata-rata selama ini per orang, supaya satu gambar buram tidak mengubah keputusan
EVERY_S = 0.15  # tiap orang dinilai paling sering sekian; ±6 ms per helm di GPU
SIZE = 224
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)


def crop_head(frame, b: Box):
    """Kotak helm diperbesar 1,5 kali dan sedikit ke bawah, supaya wajah dan talinya ikut terlihat."""
    half, cx, cy = max(b.w, b.h) * 0.75, (b.x1 + b.x2) / 2, (b.y1 + b.y2) / 2 + 0.12 * b.h
    return frame[max(0, int(cy - half)):max(0, int(cy + half)), max(0, int(cx - half)):max(0, int(cx + half))]


def _prepare(crop):
    h, w = crop.shape[:2]
    scale = SIZE / min(h, w)
    size = max(SIZE, round(w * scale)), max(SIZE, round(h * scale))
    img = cv2.resize(crop, size, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    y, x = (size[1] - SIZE) // 2, (size[0] - SIZE) // 2
    rgb = img[y:y + SIZE, x:x + SIZE, ::-1].astype(np.float32) / 255
    return ((rgb - MEAN) / STD).transpose(2, 0, 1)


class HelmetType:
    def __init__(self, file: Path | None = DEFAULT_FILE, min_score: float = MIN_SCORE, device: str | None = None):
        self.min_score = min_score
        self.seen: dict[int, deque] = defaultdict(deque)  # track id -> (waktu, nilai)
        if file:
            self._load(file, device)

    def _load(self, file, device):
        import torch  # di sini, supaya aturannya bisa dites tanpa PyTorch

        from clip_image import ClipImage
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        data = torch.load(file, map_location="cpu", weights_only=True)
        self.model = ClipImage()
        self.model.load_state_dict(data["image"])
        self.model.to(self.device, self.dtype).eval()
        self.text = data["text"].to(self.device, torch.float32)  # [helm proyek, helm motor]

    def scores(self, crops) -> list[float]:
        """Seberapa mirip helm proyek dibanding helm motor, 0..1."""
        if not crops:
            return []
        torch = self.torch
        with torch.inference_mode():
            batch = torch.from_numpy(np.stack([_prepare(c) for c in crops])).to(self.device, self.dtype)
            return (100 * self.model(batch).float() @ self.text.T).softmax(1)[:, 0].tolist()

    def keep(self, frame, persons, helmets: list[Box], now: float) -> tuple[list[Box], list[Box]]:
        """`persons`: [(track id, kotak)]. Hasilnya (helm proyek, helm yang dibuang)."""
        for tid in [t for t, q in self.seen.items() if now - q[-1][0] > WINDOW_S]:
            del self.seen[tid]  # helmnya sempat tidak terlihat: bisa jadi sudah berganti
        owned = _assign(helmets, [box for _, box in persons])
        due = []
        for (tid, _), mine in zip(persons, owned):
            if mine and (tid not in self.seen or now - self.seen[tid][-1][0] >= EVERY_S):
                crop = crop_head(frame, max(mine, key=lambda b: b.conf))
                if min(crop.shape[:2], default=0) >= 8:
                    due.append((tid, crop))
        for (tid, _), score in zip(due, self.scores([c for _, c in due])):
            self.seen[tid].append((now, score))
        drop = []
        for (tid, _), mine in zip(persons, owned):
            recent = [s for t, s in self.seen.get(tid, ()) if now - t <= WINDOW_S]
            if mine and recent and sum(recent) / len(recent) < self.min_score:
                drop += mine
        return [b for b in helmets if not any(b is d for d in drop)], drop
