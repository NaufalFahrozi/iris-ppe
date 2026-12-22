"""Contoh data simulasi untuk peluang per kelas dan topic `<prefix>/<node>/explain`.

Dipakai dashboard/sim.py dan sim_publisher.py. Angkanya karangan yang masuk akal, bukan keluaran model, jadi hanya
boleh dipakai di jalur simulasi (dashboard menandainya "SIMULASI"). Bentuk payload: docs/design.md bagian 5.
"""

import math

from features import CLASSES

# kelas -> (nama fitur di features.py, label layar, nilai contoh, dorongan ke kelas itu dalam logit)
_TOP = {
    "PATUH": [("hel_conf", "Keyakinan helm", 0.88, 2.10), ("vest_conf", "Keyakinan rompi", 0.91, 1.92),
              ("hel_top", "Posisi atas helm", -0.04, 0.94), ("vest_ioa", "Rompi di dalam badan", 0.97, 0.58),
              ("head_conf", "Kepala tanpa helm", 0.21, -0.36)],
    "TANPA_HELM": [("hel_conf", "Keyakinan helm", 0.00, 2.42), ("head_conf", "Kepala tanpa helm", 0.82, 1.63),
                   ("vest_conf", "Keyakinan rompi", 0.90, 1.08), ("hel_n", "Jumlah helm", 0, 0.47),
                   ("vest_dx", "Geser rompi", 0.11, -0.28)],
    "TANPA_ROMPI": [("vest_conf", "Keyakinan rompi", 0.00, 2.25), ("hel_conf", "Keyakinan helm", 0.87, 1.31),
                    ("vest_n", "Jumlah rompi", 0, 0.62), ("hel_top", "Posisi atas helm", -0.03, 0.51),
                    ("head_conf", "Kepala tanpa helm", 0.18, -0.33)],
    "TANPA_APD": [("vest_conf", "Keyakinan rompi", 0.00, 1.74), ("hel_conf", "Keyakinan helm", 0.00, 1.52),
                  ("head_conf", "Kepala tanpa helm", 0.79, 1.17), ("vest_n", "Jumlah rompi", 0, 0.41),
                  ("hel_dx", "Geser helm", -1.0, -0.22)],
}


def example_probs(cls: str, now: float) -> dict[str, float]:
    """Peluang contoh yang berubah pelan (bukan acak tiap pesan) dan berjumlah 1."""
    top = round(0.87 + 0.06 * math.sin(now / 9 + CLASSES.index(cls)), 3)
    others = [c for c in CLASSES if c != cls]
    probs = {c: round((1 - top) * share, 3) for c, share in zip(others, (0.5, 0.3, 0.2))}
    probs[cls] = round(1 - sum(probs.values()), 3)
    return {c: probs[c] for c in CLASSES}


def example_explain(node: str, track: int, cls: str, probs: dict[str, float], now: float) -> dict:
    sway = 1 + 0.06 * math.sin(now / 5)
    return {"ts": round(now, 3), "node": node, "track": track, "cls": cls, "p": probs,
            "top": [{"feature": f, "label": label, "value": value, "contrib": round(contrib * sway, 2)}
                    for f, label, value, contrib in _TOP[cls]]}
