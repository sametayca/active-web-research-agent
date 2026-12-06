import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import pytest
from kappa import cohen_kappa, karsilastir


def test_tam_uyum():
    assert cohen_kappa(["A", "B", "A"], ["A", "B", "A"]) == pytest.approx(1.0)


def test_bilinen_deger():
    # Dengeli marjinaller: po=0.8, pe=0.5 -> kappa=0.6
    a = ["E"] * 20 + ["E"] * 5 + ["H"] * 5 + ["H"] * 20
    b = ["E"] * 20 + ["H"] * 5 + ["E"] * 5 + ["H"] * 20
    assert cohen_kappa(a, b) == pytest.approx(0.6, abs=1e-9)
    # Dengesiz marjinaller: po=0.7, pe=0.54 -> kappa=0.16/0.46
    a = ["E"] * 25 + ["E"] * 10 + ["H"] * 5 + ["H"] * 10
    b = ["E"] * 25 + ["H"] * 10 + ["E"] * 5 + ["H"] * 10
    assert cohen_kappa(a, b) == pytest.approx(0.16 / 0.46, abs=1e-9)


def test_belirsiz_disarida(tmp_path):
    p1, p2 = tmp_path / "a.csv", tmp_path / "b.csv"
    p1.write_text("cift_id,etiket\nx,BAGIMSIZ\ny,BELIRSIZ\nz,BAGIMLI_KOPYA\n", encoding="utf-8")
    p2.write_text("cift_id,etiket\nx,BAGIMSIZ\ny,BAGIMSIZ\nz,bagimli_kopya\n", encoding="utf-8")
    a, b, say = karsilastir(str(p1), str(p2))
    assert a == ["BAGIMSIZ", "BAGIMLI_KOPYA"] and a == b
    assert say["belirsiz_veya_bos"] == 1
