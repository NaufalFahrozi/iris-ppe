"""Daftar pesan `detection` yang malformed atau tidak masuk akal, dipakai bersama oleh uji laptop (host/test_behavior.py)
dan uji board (invalid_board.py), supaya keduanya menguji hal yang sama.

Harapan per pesan:
- REJECT : pesan diabaikan. Gerbang tidak pernah terbuka, alarm zona tidak ikut padam, dan setelah 8 detik tanpa
           pesan sah node masuk FAULT.
- lainnya: pesan masih bisa dipakai dengan aman; (state gerbang, state zona) setelah pesan dikirim terus 10 detik.
"""

import json

REJECT = "REJECT"
BLOCK = ("DENIED", "ALARM")


def j(**kw) -> bytes:
    return json.dumps(kw, separators=(",", ":")).encode()


def pred(cls="TANPA_HELM", n=1, **kw) -> bytes:
    return j(person_count=n, persons=[], prediction={"cls": cls, "conf": 0.9, "model": "uji", **kw})


CASES = [
    # nama, payload, harapan
    ("json_terpotong", b'{"person_count":1,"prediction":{"cls":"PATUH"', REJECT),
    ("bukan_json", b"halo", REJECT),
    ("kosong", b"", REJECT),
    ("byte_acak", b"\xff\xfe\x00\x81{", REJECT),
    ("objek_kosong", b"{}", REJECT),
    ("array", b"[]", REJECT),
    ("null", b"null", REJECT),
    ("angka", b"123", REJECT),
    ("bersarang_dalam", b'{"prediction":' + b"[" * 60 + b"]" * 60 + b"}", REJECT),
    ("terlalu_besar", j(person_count=1, prediction={"cls": "PATUH", "conf": 0.9}, isi="x" * 3000), REJECT),
    ("tanpa_isi_orang", j(person_count=1), REJECT),
    ("prediksi_null", j(person_count=1, prediction=None), REJECT),
    ("prediksi_null_persons_kosong", j(person_count=1, prediction=None, persons=[]), REJECT),
    ("prediksi_teks", j(person_count=1, prediction="PATUH"), REJECT),
    ("prediksi_tanpa_cls", j(person_count=1, prediction={"conf": 0.9}), REJECT),
    ("cls_kosong", pred(""), REJECT),
    ("cls_angka", j(person_count=1, prediction={"cls": 1}), REJECT),
    ("patuh_tanpa_orang", pred("PATUH", 0), REJECT),
    ("jumlah_orang_negatif", pred("PATUH", -1), REJECT),
    ("jumlah_orang_teks", pred("PATUH", "1"), REJECT),
    ("jumlah_orang_hilang", j(prediction={"cls": "PATUH", "conf": 0.9}), REJECT),
    ("persons_kurang", j(person_count=2, persons=[{"id": 1, "helmet": True, "vest": True}]), REJECT),
    ("cls_tak_dikenal", pred("PATUHH"), BLOCK),
    ("cls_sangat_panjang", pred("X" * 1800), BLOCK),
    ("person_tanpa_field", j(person_count=1, persons=[{"id": 1}]), BLOCK),
    ("person_bukan_objek", j(person_count=2, persons=[1, 2]), BLOCK),
    ("helm_teks", j(person_count=1, persons=[{"helmet": "true", "vest": "true"}]), BLOCK),
    ("conf_teks", pred(conf="tinggi"), BLOCK),
    ("conf_di_luar_batas", pred(conf=9.9), BLOCK),
    ("durasi_teks", pred(violation_s="lama"), BLOCK),
    ("durasi_negatif", pred(violation_s=-5), BLOCK),
    ("durasi_tak_hingga", b'{"person_count":1,"prediction":{"cls":"TANPA_HELM","violation_s":1e60}}', BLOCK),
]
