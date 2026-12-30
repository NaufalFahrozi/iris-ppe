"""Uji aturan kepatuhan dengan kotak buatan. Jalankan: .venv\\Scripts\\python vision/test_compliance.py"""

import random

from compliance import GRANT_HOLD_S, LOST_HOLD_S, Box, ComplianceTracker, LostViolators, assign_ppe, in_roi

PERSON_A = Box(100, 100, 200, 400)  # tinggi 300: kepala y 100-205, badan y 145-325
PERSON_B = Box(300, 100, 400, 400)


def test_violator_missing_for_a_moment_still_counts():
    ok, bad = {"id": 1, "helmet": True, "vest": True}, {"id": 2, "helmet": False, "vest": True}
    lost = LostViolators()
    assert lost.update([ok, bad], {1, 2}, set(), 0.0) == []
    held = lost.update([ok], {1}, set(), 0.1)
    assert held == [bad]
    held[0].pop("vest")  # pemanggil membuang isian dari salinannya sendiri
    assert lost.update([ok], {1}, set(), LOST_HOLD_S) == [bad]
    assert lost.update([ok], {1}, set(), LOST_HOLD_S + 0.1) == [], "yang sudah pergi tidak menahan palang selamanya"


def test_lost_violator_is_dropped_when_seen_elsewhere():
    ok, bad = {"id": 1, "helmet": True, "vest": True}, {"id": 2, "helmet": False, "vest": True}
    for visible, inherited in (({1, 2}, set()), ({1, 3}, {2})):  # keluar dari area, atau nomornya berganti
        lost = LostViolators()
        lost.update([ok, bad], {1, 2}, set(), 0.0)
        assert lost.update([ok], visible, inherited, 0.1) == []
    lost = LostViolators()
    lost.update([ok], {1}, set(), 0.0)
    assert lost.update([], set(), set(), 0.1) == [], "orang patuh yang hilang tidak perlu ditahan"


def test_full_ppe():
    r = assign_ppe([PERSON_A], [Box(130, 95, 170, 130)], [Box(110, 180, 190, 300)])
    assert r == [{"helmet": True, "vest": True}]


def test_missing_vest():
    r = assign_ppe([PERSON_A], [Box(130, 95, 170, 130)], [])
    assert r == [{"helmet": True, "vest": False}]


def test_helmet_held_in_hand_does_not_count():
    # helm dipegang di pinggang (pusat y = 290, area badan bawah) bukan di kepala
    r = assign_ppe([PERSON_A], [Box(180, 270, 220, 310)], [Box(110, 180, 190, 300)])
    assert r[0]["helmet"] is False


def test_helmet_held_at_chest_does_not_count():
    # helm diangkat di depan dada (tepi atas y = 190, 30% dari atas kotak orang)
    r = assign_ppe([PERSON_A], [Box(130, 190, 170, 225)], [])
    assert r[0]["helmet"] is False


def test_closeup_whole_head_helmet_counts():
    # close-up: kotak orang hanya badan atas, kotak helm membungkus seluruh kepala (pusatnya di 37% kotak orang)
    person = Box(0, 148, 1440, 2560)
    r = assign_ppe([person], [Box(1, 82, 1318, 1903)], [])
    assert r[0]["helmet"] is True


def test_ppe_goes_to_nearest_person_only():
    # dua orang, satu helm milik B; A tidak boleh ikut dianggap memakai helm
    r = assign_ppe([PERSON_A, PERSON_B], [Box(330, 95, 370, 130)], [])
    assert r[0]["helmet"] is False and r[1]["helmet"] is True


def test_roi_uses_feet_point():
    roi = [(0.0, 0.5), (0.5, 0.5), (0.5, 1.0), (0.0, 1.0)]  # kuadran kiri bawah
    assert in_roi(PERSON_A, roi, 800, 600)      # kaki (150, 400) -> (0.19, 0.67)
    assert not in_roi(PERSON_B, roi, 300, 600)  # kaki (350, 400) -> (1.17, 0.67)


def test_vote_smooths_flicker_and_timer():
    t = ComplianceTracker()
    for i in range(6):
        s = t.update(1, True, True, now=i * 0.5)
    assert s["violation_s"] == 0.0
    s = t.update(1, False, True, now=3.0)       # satu frame helm hilang: mayoritas masih patuh
    assert s["helmet"] is True
    for i in range(8):
        s = t.update(1, False, True, now=3.5 + i * 0.5)
    assert s["helmet"] is False and s["violation_s"] > 0
    t.prune(now=100)
    assert not t.tracks


def test_no_flapping_at_high_fps():
    # Regresi uji video: helm terdeteksi ~1 dari 3 frame pada 35 FPS -> status harus stabil (tidak berkedip)
    t = ComplianceTracker()
    flips, prev = 0, None
    for i in range(140):  # 4 detik
        s = t.update(1, i % 3 == 0, True, now=i / 35)
        if i > 35:
            flips += prev is not None and s["helmet"] != prev
            prev = s["helmet"]
    assert flips == 0 and prev is False


def test_new_track_confirmed_after_min_age():
    t = ComplianceTracker()
    assert t.update(5, False, False, 0.0)["confirmed"] is False   # baru muncul: belum dihitung
    assert t.update(5, False, False, 0.5)["confirmed"] is False
    assert t.update(5, False, False, 1.0)["confirmed"] is True    # bertahan 1 s: dihitung


def test_relinked_track_keeps_confirmation():
    t = ComplianceTracker()
    t.update(1, True, True, 0.0, Box(100, 100, 200, 400))
    t.update(1, True, True, 2.0, Box(100, 100, 200, 400))
    # ID berganti (1 -> 2) di posisi yang sama: langsung terkonfirmasi, tidak menunggu 1 s lagi
    assert t.update(2, True, True, 2.5, Box(105, 100, 205, 400))["confirmed"] is True


def test_violation_timer_survives_id_switch():
    # Uji video zona: orang yang sama mendapat ID baru -> timer pelanggaran harus berlanjut, bukan reset
    t = ComplianceTracker()
    for i in range(20):  # 2 detik melanggar dengan ID 7
        t.update(7, False, True, now=i * 0.1, box=Box(100, 100, 150, 250))
    s = t.update(42, False, True, now=2.3, box=Box(105, 102, 155, 252))  # ID baru, posisi hampir sama
    assert s["violation_s"] >= 2.0
    far = t.update(99, False, True, now=2.4, box=Box(600, 100, 650, 250))  # orang lain, jauh -> state baru
    assert far["violation_s"] == 0.0


def test_swapping_helmet_for_vest_is_never_compliant():
    # Helm dipasang tepat saat rompi dilepas: helm dan rompi tidak pernah dipakai bersamaan, jadi tidak boleh PATUH
    for n in range(2, 40):
        t = ComplianceTracker()
        for i in range(2 * n):
            s = t.update(1, i >= n, i < n, now=0.95 * i / (2 * n))
            assert not (s["helmet"] and s["vest"]), f"PATUH di frame {i} dari {2 * n}"
        assert s["violation_s"] == round(0.95 * (2 * n - 1) / (2 * n), 1), "timer pelanggaran tidak boleh diulang"


def test_compliant_needs_more_than_half_of_the_frames():
    TT, TF, FT, FF = (True, True), (True, False), (False, True), (False, False)
    for frames in ([TT, TF, FT, FF] * 5, [TF] * 10 + [TT] * 10 + [FT] * 10, [TT] * 5 + [FT] * 5):
        t = ComplianceTracker()
        for i, (helmet, vest) in enumerate(frames):
            s = t.update(1, helmet, vest, now=0.95 * i / len(frames))
        assert not (s["helmet"] and s["vest"]), frames
    t = ComplianceTracker()
    for i in range(20):
        s = t.update(1, i % 5 != 0, i % 5 != 1, now=i / 20)  # 60% lengkap
    assert s["helmet"] and s["vest"]


def test_flickering_compliant_person_never_reaches_zone_warning():
    # Orang patuh, helm dan rompi masing-masing hanya terdeteksi 70% frame, 21 FPS selama 10 menit. Kelasnya boleh ragu
    # (gerbang menunggu), tapi timer zona tidak boleh menumpuk sampai peringatan 3 detik
    t, r = ComplianceTracker(), random.Random(0)
    worst = max(t.update(1, r.random() < 0.7, r.random() < 0.7, now=i / 21)["violation_s"] for i in range(21 * 600))
    assert worst < 3, worst


def test_flickering_compliant_person_is_not_called_without_ppe():
    # Helm dan rompi masing-masing terlihat di 55% frame, 35% bersamaan: belum tentu patuh, tapi juga bukan TANPA_APD
    # (di zona kelas itu langsung alarm setelah 1 detik)
    frames = [(True, True)] * 7 + [(False, False)] * 5 + [(True, False)] * 4 + [(False, True)] * 4
    t = ComplianceTracker()
    settled = [t.update(1, *frames[i * 7 % 20], now=i / 20) for i in range(200)][40:]
    assert not any(s["helmet"] and s["vest"] for s in settled)
    assert all(s["helmet"] or s["vest"] for s in settled)


def test_track_from_before_camera_gap_is_forgotten():
    # Kamera putus 60 s lalu ByteTrack memakai nomor yang sama: orangnya belum tentu sama
    t = ComplianceTracker()
    for i in range(20):
        t.update(1, False, True, now=i / 10, box=PERSON_A)
    s = t.update(1, False, True, now=62.0, box=PERSON_A)
    assert s["violation_s"] == 0.0 and s["confirmed"] is False


def test_occluded_violator_keeps_state_when_back():
    # Pelanggar (1) tertutup orang patuh yang lewat (2), lalu terlihat lagi: tetap dihitung, tidak mulai dari nol
    t = ComplianceTracker()
    for i in range(30):
        t.update(1, True, False, now=i / 10, box=PERSON_A)
    for i in range(30, 35):
        t.update(2, True, True, now=i / 10, box=Box(130, 105, 235, 405))
    s = t.update(1, True, False, now=3.5, box=PERSON_A)
    assert s["confirmed"] is True and s["violation_s"] >= 3.0
    # state yang sudah diwariskan tidak menular ke orang ketiga selama pemilik aslinya belum terlihat lagi
    t = ComplianceTracker()
    for i in range(20):
        t.update(1, False, True, now=i / 10, box=PERSON_A)
    assert t.update(2, False, True, now=2.0, box=PERSON_A)["violation_s"] >= 1.9
    t.update(2, False, True, now=2.1, box=PERSON_A)
    assert t.update(3, False, True, now=2.1, box=Box(110, 100, 210, 400))["violation_s"] == 0.0


def test_visible_person_is_never_inherited_from():
    near = Box(220, 100, 320, 400)  # 120 px dari PERSON_A, masih dalam jarak relink
    # Pelanggar baru (2) diproses lebih dulu daripada orang patuh (1) di frame yang sama
    t = ComplianceTracker()
    for i in range(60):
        t.update(1, True, True, now=i / 30, box=PERSON_A, visible={1})
    for i in range(60, 80):
        s = t.update(2, False, False, now=i / 30, box=near, visible={1, 2})
        t.update(1, True, True, now=i / 30, box=PERSON_A, visible={1, 2})
        assert not s["helmet"] and not s["confirmed"], "status patuh diambil dari orang yang masih tampak"
    # Orang patuh baru (2) di sebelah pelanggar 7,9 detik (1): timernya tidak ikut
    t = ComplianceTracker()
    for i in range(80):
        t.update(1, True, False, now=i / 10, box=PERSON_A, visible={1})
    s = t.update(2, True, True, now=8.0, box=near, visible={1, 2})
    assert s["violation_s"] == 0.0 and s["vest"] and not s["confirmed"]


def test_track_is_inherited_only_once():
    t = ComplianceTracker()
    for i in range(20):
        t.update(1, True, True, now=i / 10, box=PERSON_A, visible={1})
    assert t.update(2, True, True, now=2.0, box=PERSON_A, visible={2})["confirmed"]
    t.update(1, True, True, now=2.1, box=PERSON_A, visible={1, 2})  # yang asli terlihat lagi, lalu tertutup lagi
    far = Box(300, 100, 400, 400)
    t.update(2, True, True, now=2.2, box=far, visible={2, 3})
    assert not t.update(3, False, False, now=2.2, box=Box(60, 100, 160, 400), visible={2, 3})["confirmed"]


def test_reappeared_inherited_violator_is_still_held_by_lost_violators():
    """Regresi uji webcam: track pelanggar yang pernah diwariskan lalu muncul lagi (setelah pewarisnya pergi)
    harus tetap ditahan LostViolators saat kedip 1 frame, supaya tidak memicu DENIED -> IDLE -> DENIED berulang."""
    t, lost = ComplianceTracker(), LostViolators()
    for i in range(21):
        st = t.update(82, False, False, now=i * 0.1, box=PERSON_A, visible={82})
        if st["confirmed"]:
            lost.update([{"id": 82, "helmet": False, "vest": False}], {82}, t.inherited(), i * 0.1)
    # t=2.1: 82 hilang sekejap, 120 muncul di dekatnya dan mewarisi 82 -> 82 tidak ikut ditahan dobel
    t.update(120, False, False, now=2.1, box=PERSON_A, visible={120})
    assert 82 in t.inherited()
    assert lost.update([{"id": 120, "helmet": False, "vest": False}], {120}, t.inherited(), 2.1) == []
    # t=2.2..3.5: 82 muncul lagi dan 120 sudah pergi lebih dari LOST_HOLD_S -> 82 kembali jadi track aktif sendiri
    for i in range(14):
        now = round(2.2 + i * 0.1, 1)
        t.update(82, False, False, now=now, box=PERSON_A, visible={82})
        assert 82 not in t.inherited()
        lost.update([{"id": 82, "helmet": False, "vest": False}], {82}, t.inherited(), now)
    # t=3.6: 82 kedip 1 frame -> harus tetap ditahan selama LOST_HOLD_S
    held = lost.update([], set(), t.inherited(), 3.6)
    assert len(held) == 1 and held[0]["id"] == 82, held


def test_substitute_is_not_settled():
    """A yang patuh hilang, B langsung berdiri di tempatnya: riwayat A diwarisi, tetapi B belum boleh memicu izin."""
    t = ComplianceTracker()
    box = Box(100, 100, 200, 400)
    for i in range(41):
        a = t.update(1, True, True, i * 0.05, box, {1})
    b = t.update(2, False, False, 2.1, box, {2})
    assert a["settled"] and b["confirmed"] and b["helmet"] and not b["settled"], (a, b)
    for i in range(1, 22):
        b = t.update(2, False, False, 2.1 + i * 0.05, box, {2})
    assert b["settled"] and not b["helmet"], b


def test_compliance_must_last_before_opening():
    """Pelanggar yang sesaat terbaca patuh (rambut dikira helm) tidak boleh membuka palang; patuh yang bertahan boleh."""
    t = ComplianceTracker()
    for i in range(60):
        s = t.update(1, False, True, now=i / 20, box=PERSON_A, visible={1})
    assert s["settled"], "pelanggar tidak perlu ditunggu: palang memang tertutup"
    seen = [(i / 20, t.update(1, True, True, now=3 + i / 20, box=PERSON_A, visible={1})) for i in range(60)]
    turned = next(at for at, s in seen if s["helmet"])
    opened = next(at for at, s in seen if s["helmet"] and s["settled"])
    assert abs(opened - turned - GRANT_HOLD_S) < 0.06, (turned, opened)
    # patuh hanya 0,7 detik menurut voting, lalu kembali tanpa helm: tidak pernah siap dibuka
    t, ready = ComplianceTracker(), []
    for i in range(120):
        s = t.update(1, 40 <= i < 54, True, now=i / 20, box=PERSON_A, visible={1})
        ready.append(s["helmet"] and s["settled"])
    assert not any(ready)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")
