"""Aturan kepatuhan APD IRIS: kaitkan helm & rompi ke orang berdasarkan posisi kotak (tanpa kelas "no-helmet").

Kotak dalam piksel (x1, y1, x2, y2). Kelas model: 0 person, 1 head, 2 helmet, 3 safety-vest.
"""

from collections import Counter, deque
from dataclasses import dataclass, field, replace

PERSON, HEAD, HELMET, VEST = 0, 1, 2, 3

# Area relatif terhadap kotak orang (0 = atas, 1 = bawah)
HELMET_TOP_ZONE = (-0.1, 0.2)  # tepi atas helm harus di sini (helm dipakai = di puncak kepala)
TORSO_ZONE = (0.15, 0.75)      # pusat rompi harus di sini
# Helm memakai tepi atas, bukan pusat: kotak helm sebagian dataset membungkus seluruh kepala, sehingga pada close-up
# (kepala memenuhi separuh kotak orang) pusatnya jatuh di bawah area kepala walau helm jelas dipakai.


@dataclass
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    conf: float = 1.0

    @property
    def cx(self): return (self.x1 + self.x2) / 2

    @property
    def cy(self): return (self.y1 + self.y2) / 2

    @property
    def w(self): return self.x2 - self.x1

    @property
    def h(self): return self.y2 - self.y1


def _inside_zone(item: Box, person: Box, zone: tuple[float, float], margin: float = 0.1, use_top: bool = False) -> bool:
    """Pusat item (atau tepi atasnya jika use_top) berada dalam rentang vertikal `zone` dan horizontal kotak orang."""
    rel_y = ((item.y1 if use_top else item.cy) - person.y1) / max(person.h, 1e-6)
    in_x = person.x1 - margin * person.w <= item.cx <= person.x2 + margin * person.w
    return in_x and zone[0] <= rel_y <= zone[1]


def assign_ppe(persons: list[Box], helmets: list[Box], vests: list[Box]) -> list[dict]:
    """Untuk tiap orang: apakah ada helm di area kepala dan rompi di area badan.

    Satu item APD hanya diberikan ke satu orang (yang pusatnya paling dekat), agar orang tanpa helm yang berdiri di
    belakang orang berhelm tidak ikut dianggap patuh.
    """
    result = [{"helmet": False, "vest": False} for _ in persons]
    for items, key, zone, use_top in ((helmets, "helmet", HELMET_TOP_ZONE, True), (vests, "vest", TORSO_ZONE, False)):
        for it in items:
            candidates = [i for i, p in enumerate(persons) if _inside_zone(it, p, zone, use_top=use_top)]
            if not candidates:
                continue
            best = min(candidates, key=lambda i: (persons[i].cx - it.cx) ** 2 + (persons[i].cy - it.cy) ** 2)
            result[best][key] = True
    return result


def in_roi(person: Box, roi: list[tuple[float, float]] | None, width: int, height: int) -> bool:
    """Titik kaki orang (tengah bawah kotak) di dalam poligon ROI (koordinat ternormalisasi 0..1)."""
    if not roi:
        return True
    x, y = person.cx / width, person.y2 / height
    inside = False
    for (x1, y1), (x2, y2) in zip(roi, roi[1:] + roi[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            inside = not inside
    return inside


VOTE_WINDOW_S = 1.0  # status APD = mayoritas deteksi dalam jendela waktu ini (tidak bergantung FPS)
GRANT_HOLD_S = 1.0  # patuh harus bertahan selama ini sebelum palang boleh terbuka
LOST_HOLD_S = 1.0  # pelanggar yang hilang dari deteksi selama ini masih dianggap di tempat
MIN_TRACK_AGE_S = 1.0  # orang baru dihitung setelah terlihat selama ini (deteksi palsu sesaat, mis. benda di tepi frame)


@dataclass
class TrackState:
    """Riwayat per track ID: voting dalam jendela waktu agar status tidak berkedip, plus timer pelanggaran."""
    history: deque = field(default_factory=deque)  # (waktu, helm, rompi)
    violation_since: float | None = None
    compliant_since: float | None = None  # tidak diwariskan
    last_seen: float = 0.0
    first_seen: float | None = None  # ikut diwariskan
    id_since: float | None = None    # sejak ID ini sendiri muncul; tidak diwariskan
    inherited: bool = False  # sudah pernah diwariskan ke ID lain
    inherited_by: int | None = None  # ID pewaris; untuk cek apakah masih aktif mewakili track ini

    def update(self, helmet: bool, vest: bool, now: float, window_s: float = VOTE_WINDOW_S) -> dict:
        self.history.append((now, helmet, vest))
        while self.history and now - self.history[0][0] > window_s:
            self.history.popleft()
        self.last_seen = now
        if self.first_seen is None:
            self.first_seen = now
        if self.id_since is None:
            self.id_since = now
        n = len(self.history)
        h = sum(x[1] for x in self.history) * 2 >= n  # mayoritas (seri dianggap patuh)
        v = sum(x[2] for x in self.history) * 2 >= n
        # Helm dan rompi bisa sama-sama mayoritas tanpa pernah dipakai bersamaan (helm dipasang saat rompi dilepas).
        # Patuh (izin gerbang) hanya kalau lebih dari separuh frame menunjukkan keduanya sekaligus. Timer pelanggaran zona
        # cukup seperempat: kalau disamakan, helm dan rompi yang berkedip di orang patuh menumpuk jadi peringatan palsu.
        count = Counter(x[1:] for x in self.history)
        both = count.pop((True, True), 0)
        reset_timer = h and v and both * 4 > n
        if h and v and both * 2 <= n:
            if len(count) > 1:  # helm dan rompi sama-sama sering terlihat, jadi bukan TANPA_APD (zona langsung alarm)
                count.pop((False, False), None)
            h, v = next(x[1:] for x in reversed(self.history) if count[x[1:]] == max(count.values()))  # seri: terbaru
        if reset_timer:
            self.violation_since = None
        elif self.violation_since is None:
            self.violation_since = now
        self.compliant_since = (now if self.compliant_since is None else self.compliant_since) if h and v else None
        held = self.compliant_since is None or now - self.compliant_since >= GRANT_HOLD_S
        return {"helmet": h, "vest": v,
                "violation_s": 0.0 if self.violation_since is None else round(now - self.violation_since, 1),
                "confirmed": now - self.first_seen >= MIN_TRACK_AGE_S,
                # ID baru yang mewarisi riwayat bisa jadi orang lain yang menggantikan: palang menunggu dulu
                "settled": now - self.id_since >= MIN_TRACK_AGE_S and held}


class LostViolators:
    """Pelanggar yang lenyap sekejap dari deteksi tetap dihitung selama LOST_HOLD_S dengan data terakhirnya.

    Tanpa ini, satu frame tanpa kotaknya cukup untuk membuat sisa rombongan terbaca patuh dan palang mulai membuka."""

    def __init__(self):
        self.last: dict[int, tuple[float, dict]] = {}

    def update(self, people: list[dict], visible, inherited, now: float) -> list[dict]:
        """`visible`: semua ID di frame ini; `inherited`: ID yang riwayatnya sudah dibawa ID baru, jadi orangnya masih ada."""
        for tid in visible:  # terlihat lagi, sudah lengkap, atau sudah keluar dari area
            self.last.pop(tid, None)
        lost = [(tid, dict(p)) for tid, (t, p) in self.last.items() if now - t <= LOST_HOLD_S and tid not in inherited]
        self.last = {tid: self.last[tid] for tid, _ in lost}
        self.last.update({p["id"]: (now, dict(p)) for p in people if not (p["helmet"] and p["vest"])})
        return [p for _, p in lost]


class ComplianceTracker:
    """Kumpulan TrackState per ID; track yang hilang lebih dari `forget_s` dibuang.

    Jika tracker memberi ID baru untuk orang yang sama (ID switch, sering terjadi pada objek kecil/terhalang), state
    diwariskan dari track yang baru hilang (<= `relink_s`) dan posisinya dekat, agar timer pelanggaran tidak reset.
    Yang diwariskan salinannya: kalau ID lama terlihat lagi (tadi cuma tertutup orang lain), ia tidak mulai dari nol.
    Orang yang masih tampak di frame ini tidak pernah diwarisi; karena itu update() perlu tahu semua ID di frame (visible).
    """

    def __init__(self, forget_s: float = 3.0, relink_s: float = 1.5, relink_dist: float = 0.6):
        self.tracks: dict[int, TrackState] = {}
        self.where: dict[int, tuple[float, float, float]] = {}  # id -> (cx, cy, tinggi) terakhir
        self.forget_s, self.relink_s, self.relink_dist = forget_s, relink_s, relink_dist

    def _relink(self, track_id: int, box: Box, now: float, visible) -> None:
        best, best_d = None, None
        for tid, st in self.tracks.items():
            if tid in visible or st.inherited or st.last_seen >= now or now - st.last_seen > self.relink_s \
                    or tid not in self.where:
                continue
            cx, cy, h = self.where[tid]
            d = ((cx - box.cx) ** 2 + (cy - box.cy) ** 2) ** 0.5
            if d <= self.relink_dist * max(h, box.h) and (best_d is None or d < best_d):
                best, best_d = tid, d
        if best is not None:
            old = self.tracks[best]
            self.tracks[track_id] = replace(old, history=deque(old.history), id_since=None, compliant_since=None)
            old.inherited = True
            old.inherited_by = track_id

    def update(self, track_id: int, helmet: bool, vest: bool, now: float, box: Box | None = None, visible=()) -> dict:
        self.prune(now)  # setelah kamera putus lama, ID yang sama belum tentu orang yang sama
        if track_id not in self.tracks and box is not None:
            self._relink(track_id, box, now, visible)
        state = self.tracks.setdefault(track_id, TrackState())
        if box is not None:
            self.where[track_id] = (box.cx, box.cy, box.h)
        return state.update(helmet, vest, now)

    def inherited(self) -> set[int]:
        """ID yang saat ini sedang diwakili pewarisnya (belum terlihat lagi sesudah pewaris terakhir tampak)."""
        out = set()
        for tid, st in self.tracks.items():
            if not st.inherited:
                continue
            heir = self.tracks.get(st.inherited_by)
            if heir is not None and heir.last_seen >= st.last_seen:
                out.add(tid)
        return out

    def prune(self, now: float) -> None:
        for tid in [t for t, s in self.tracks.items() if now - s.last_seen > self.forget_s]:
            del self.tracks[tid]
            self.where.pop(tid, None)
