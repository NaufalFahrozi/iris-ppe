"""Fitur per orang dari deteksi YOLO, untuk classifier scikit-learn (Stage 3).

YOLO menemukan kotak person/head/helmet/safety-vest. Modul ini mengubah kotak-kotak itu menjadi satu baris angka per
orang (confidence dan posisi relatif helm/rompi/kepala terhadap badan orang). Classifier lalu belajar dari data berlabel
apakah APD benar-benar *dipakai*, menggantikan threshold geometri buatan tangan di compliance.py.

Kelas (label) yang dipelajari:
    PATUH       helm + rompi dipakai
    TANPA_HELM  rompi dipakai, helm tidak (termasuk helm dipegang/ditenteng)
    TANPA_ROMPI helm dipakai, rompi tidak (termasuk rompi disampirkan/dipegang)
    TANPA_APD   keduanya tidak dipakai
"""

from compliance import Box

CLASSES = ["PATUH", "TANPA_HELM", "TANPA_ROMPI", "TANPA_APD"]
SEVERITY = {"TANPA_APD": 3, "TANPA_HELM": 2, "TANPA_ROMPI": 1, "PATUH": 0}
MISSING_VALUE = -1.0  # nilai posisi bila item tidak terdeteksi (decision tree bisa memisahkannya)

FEATURES = [
    # orang
    "p_conf", "p_w", "p_h", "p_aspect", "p_bottom", "brightness",
    # helm terbaik milik orang ini
    "hel_conf", "hel_top", "hel_cy", "hel_dx", "hel_w", "hel_ioa", "hel_n",
    # rompi terbaik
    "vest_conf", "vest_cy", "vest_dx", "vest_w", "vest_h", "vest_ioa", "vest_n",
    # kepala terbaik (kepala terlihat tanpa helm = petunjuk kuat)
    "head_conf", "head_top", "head_hel_iou",
]

# Fitur konteks orang (ukuran, posisi di frame, brightness kotak) tetap dicatat di CSV, tapi tidak dipakai model.
# Dengan data rekaman tim, nilai-nilai ini lebih banyak menandai *segmen rekaman* (siapa, berdiri di mana, lampu apa)
# daripada APD-nya, sehingga model menghafal segmen. Uji leave-one-segment-out 2026-12-09: macro F1 Logistic Regression
# 0,751 dengan semua fitur vs 0,780 tanpa fitur konteks (Random Forest 0,664 vs 0,747).
CONTEXT_FEATURES = ["p_conf", "p_w", "p_h", "p_aspect", "p_bottom", "brightness"]
MODEL_FEATURES = [f for f in FEATURES if f not in CONTEXT_FEATURES]


def cls_from_ppe(helmet: bool, vest: bool) -> str:
    if helmet and vest:
        return "PATUH"
    if vest:
        return "TANPA_HELM"
    if helmet:
        return "TANPA_ROMPI"
    return "TANPA_APD"


def ppe_from_cls(cls: str) -> tuple[bool, bool]:
    """(helm, rompi) yang dipakai menurut kelas."""
    return cls in ("PATUH", "TANPA_ROMPI"), cls in ("PATUH", "TANPA_HELM")


def _ioa(item: Box, region: Box) -> float:
    """Porsi luas `item` yang berada di dalam `region` (0..1)."""
    iw = max(0.0, min(item.x2, region.x2) - max(item.x1, region.x1))
    ih = max(0.0, min(item.y2, region.y2) - max(item.y1, region.y1))
    return iw * ih / max(item.w * item.h, 1e-6)


def _iou(a: Box, b: Box) -> float:
    iw = max(0.0, min(a.x2, b.x2) - max(a.x1, b.x1))
    ih = max(0.0, min(a.y2, b.y2) - max(a.y1, b.y1))
    inter = iw * ih
    return inter / max(a.w * a.h + b.w * b.h - inter, 1e-6)


def _expanded(p: Box) -> Box:
    """Kotak orang diperlebar sedikit (helm di puncak kepala sering menonjol di atas kotak person)."""
    return Box(p.x1 - 0.1 * p.w, p.y1 - 0.15 * p.h, p.x2 + 0.1 * p.w, p.y2)


def _assign(items: list[Box], persons: list[Box], min_ioa: float = 0.3) -> list[list[Box]]:
    """Tiap item diberikan ke satu orang: yang paling banyak menampung item itu, seri -> pusat terdekat."""
    out: list[list[Box]] = [[] for _ in persons]
    regions = [_expanded(p) for p in persons]
    for it in items:
        scored = [(_ioa(it, r), -((p.cx - it.cx) ** 2 + (p.cy - it.cy) ** 2), i)
                  for i, (p, r) in enumerate(zip(persons, regions))]
        scored = [s for s in scored if s[0] >= min_ioa]
        if scored:
            out[max(scored)[2]].append(it)
    return out


def _brightness(gray, p: Box) -> float:
    """Rata-rata brightness area orang (0..1). gray = citra grayscale numpy, boleh None."""
    if gray is None:
        return MISSING_VALUE
    h, w = gray.shape[:2]
    x1, y1 = max(0, int(p.x1)), max(0, int(p.y1))
    x2, y2 = min(w, int(p.x2)), min(h, int(p.y2))
    if x2 <= x1 or y2 <= y1:
        return MISSING_VALUE
    return round(float(gray[y1:y2, x1:x2].mean()) / 255.0, 4)


def helmet_is_bright(gray, b: Box, min_ratio: float) -> bool:
    """Helm tim putih/terang. Rambut gelap dari belakang kadang terdeteksi sebagai helm, tapi separuh atas kotaknya jauh
    lebih gelap daripada rata-rata gambar. min_ratio 0 = pengaman mati (untuk helm gelap)."""
    x1, x2, q = max(0, int(b.x1)), int(b.x2), int(b.x2 - b.x1) // 4
    crop = gray[max(0, int(b.y1)):int(b.y1 + b.y2) // 2, x1 + q:x2 - q]
    return min_ratio <= 0 or crop.size == 0 or crop.mean() >= min_ratio * gray.mean()


# Di bawah ini palang ditahan (run_vision.py --min-light). Pada foto uji yang digelapkan, orang yang tidak terbaca naik dari
# 11% ke sekitar 35% di titik ini, dan rekaman kami sendiri tidak ada yang segelap ini. Rinciannya di docs/testing-log.md
MIN_LIGHT = 0.08


class DarkGuard:
    """Apakah gambar terlalu gelap untuk membuka palang. Batas terangnya sedikit lebih tinggi dan perubahan harus bertahan
    `hold_s`, supaya lampu yang berkedip atau orang yang lewat dekat lensa tidak membuat palang ditahan dan dilepas terus."""

    def __init__(self, min_light: float = MIN_LIGHT, hold_s: float = 1.0):
        self.min_light, self.hold_s = min_light, hold_s
        self.dark: bool | None = None  # None = belum ada gambar; gambar pertama langsung menentukan
        self.since: float | None = None

    def update(self, light: float | None, now: float) -> bool:
        if light is None or self.min_light <= 0:
            return False
        seen = light < self.min_light * (1.25 if self.dark else 1)
        if self.dark is None:
            self.dark = seen
        elif seen == self.dark:
            self.since = None
        else:
            self.since = now if self.since is None else self.since
            if now - self.since >= self.hold_s:
                self.dark, self.since = seen, None
        return self.dark


def frame_brightness(gray) -> float | None:
    """Rata-rata brightness SELURUH frame kamera (0..1), pengganti sensor cahaya.

    Bukan fitur model (tidak masuk FEATURES). Dicatat di setiap baris dataset dan dikirim di payload detection,
    supaya akurasi bisa dianalisis per kondisi cahaya dan dashboard bisa menampilkan trennya.
    """
    if gray is None or gray.size == 0:
        return None
    return round(float(gray.mean()) / 255.0, 4)


def person_features(persons: list[Box], helmets: list[Box], vests: list[Box], heads: list[Box],
                    frame_w: int, frame_h: int, gray=None) -> list[dict]:
    """Satu dict fitur (key = FEATURES) per orang, urutan sama dengan `persons`."""
    hel_of, vest_of, head_of = _assign(helmets, persons), _assign(vests, persons), _assign(heads, persons)
    rows = []
    for i, p in enumerate(persons):
        pw, ph = max(p.w, 1e-6), max(p.h, 1e-6)
        r = {
            "p_conf": round(p.conf, 4),
            "p_w": round(pw / frame_w, 4),
            "p_h": round(ph / frame_h, 4),
            "p_aspect": round(ph / pw, 4),
            "p_bottom": round(p.y2 / frame_h, 4),
            "brightness": _brightness(gray, p),
        }
        hel = max(hel_of[i], key=lambda b: b.conf, default=None)
        r.update({
            "hel_conf": round(hel.conf, 4) if hel else 0.0,
            "hel_top": round((hel.y1 - p.y1) / ph, 4) if hel else MISSING_VALUE,
            "hel_cy": round((hel.cy - p.y1) / ph, 4) if hel else MISSING_VALUE,
            "hel_dx": round(abs(hel.cx - p.cx) / pw, 4) if hel else MISSING_VALUE,
            "hel_w": round(hel.w / pw, 4) if hel else MISSING_VALUE,
            "hel_ioa": round(_ioa(hel, p), 4) if hel else MISSING_VALUE,
            "hel_n": len(hel_of[i]),
        })
        vest = max(vest_of[i], key=lambda b: b.conf, default=None)
        r.update({
            "vest_conf": round(vest.conf, 4) if vest else 0.0,
            "vest_cy": round((vest.cy - p.y1) / ph, 4) if vest else MISSING_VALUE,
            "vest_dx": round(abs(vest.cx - p.cx) / pw, 4) if vest else MISSING_VALUE,
            "vest_w": round(vest.w / pw, 4) if vest else MISSING_VALUE,
            "vest_h": round(vest.h / ph, 4) if vest else MISSING_VALUE,
            "vest_ioa": round(_ioa(vest, p), 4) if vest else MISSING_VALUE,
            "vest_n": len(vest_of[i]),
        })
        head = max(head_of[i], key=lambda b: b.conf, default=None)
        r.update({
            "head_conf": round(head.conf, 4) if head else 0.0,
            "head_top": round((head.y1 - p.y1) / ph, 4) if head else MISSING_VALUE,
            "head_hel_iou": round(_iou(head, hel), 4) if head and hel else 0.0,
        })
        rows.append(r)
    return rows

