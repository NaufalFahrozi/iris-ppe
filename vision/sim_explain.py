"""Contoh data simulasi untuk peluang per kelas dan topic `<prefix>/<node>/explain`.

Dipakai dashboard/sim.py dan sim_publisher.py. Angkanya karangan yang masuk akal, bukan keluaran model, jadi hanya
boleh dipakai di jalur simulasi (dashboard menandainya "SIMULASI"). Bentuk payload: docs/design.md bagian 5.
"""

import math

from explain import ITEMS
from features import CLASSES

# kelas -> (benda, keyakinan deteksi contoh, dorongan ke kelas itu dalam logit), susunannya sama dengan explain.py
_TOP = {
    "PATUH": [("hel", 0.88, 2.10), ("vest", 0.91, 1.92), ("head", 0.21, -0.36)],
    "TANPA_HELM": [("hel", 0.00, 2.42), ("head", 0.82, 0.63), ("vest", 0.90, -0.28)],
    "TANPA_ROMPI": [("vest", 0.00, 2.85), ("hel", 0.87, 0.41), ("head", 0.18, 0.13)],
    "TANPA_APD": [("vest", 0.00, 4.24), ("hel", 0.00, 3.12), ("head", 0.79, -0.47)],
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
            "top": [{"feature": f, "label": ITEMS[f], "value": value, "contrib": round(contrib * sway, 2)}
                    for f, value, contrib in _TOP[cls]]}
