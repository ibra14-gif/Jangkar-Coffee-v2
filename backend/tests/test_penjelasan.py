"""Tes penjelasan tahap Tsukamoto: yang ditampilkan harus sama dengan yang dihitung."""
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fuzzy_core import keanggotaan_harga_pas, tsukamoto_tempat  # noqa: E402
from penjelasan import angka, jelaskan  # noqa: E402

MASUKAN = list(itertools.product(
    (0, 0.186, 1.762, 4, 10, 13.5), (3.0, 4.2, 4.6, 5.0), (5000, 15000, 18000, 21000, 60000), (True, False),
))


def baca_kurva(kurva, x):
    """Nilai garis patah di x, seperti yang terlihat di grafik."""
    for (x1, y1), (x2, y2) in zip(kurva, kurva[1:]):
        if x1 <= x <= x2:
            return y1 if x2 == x1 else y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    raise AssertionError(f"{x} di luar grafik {kurva}")


class Penjelasan(unittest.TestCase):
    def test_skor_sama_dengan_perhitungan_rekomendasi(self):
        for d, r, h, hemat in MASUKAN:
            j = jelaskan(d, r, h, 18728.0, hemat)
            z, zs = tsukamoto_tempat(d, r, keanggotaan_harga_pas(h, 18728.0)[1], hemat)
            self.assertEqual(j["defuzzifikasi"]["z"], z)
            self.assertEqual([(a["alpha"], a["z"]) for a in j["aturan"]], zs)

    def test_titik_di_grafik_sama_dengan_derajat(self):
        for d, r, h, hemat in MASUKAN:
            for v in jelaskan(d, r, h, 18728.0, hemat)["variabel"]:
                for s in v["himpunan"]:
                    self.assertAlmostEqual(baca_kurva(s["kurva"], v["nilai"]), s["nilai"],
                                           msg=f"{s['kunci']} di {v['nilai']}")

    def test_rumus_ringkas_sama_dengan_rata_rata_terbobot(self):
        for d, r, h, hemat in MASUKAN:
            j = jelaskan(d, r, h, 18728.0, hemat)
            tinggi = [a["alpha"] for a in j["aturan"] if a["konsekuen"] == "tinggi"]
            self.assertAlmostEqual(100 * sum(tinggi) / 3, j["defuzzifikasi"]["z"])

    def test_rumus_berisi_angka_masukan(self):
        j = jelaskan(4, 4.6, 21000, 20000)
        jarak, _, harga = j["variabel"]
        self.assertEqual(jarak["himpunan"][0]["rumus"], "(10 − 4,000) / 10 = 0,600")
        self.assertEqual([s["kunci"] for s in harga["himpunan"]], ["murah", "mahal"])
        self.assertEqual(harga["himpunan"][1]["rumus"], "(21.000 − 16.000) / (24.000 − 16.000) = 0,625")
        self.assertEqual(j["aturan"][0]["rumus_alpha"], "min(0,600; 0,500) = 0,500")
        self.assertEqual(j["aturan"][1]["rumus_z"], "100 × (1 − 0,500) = 50,00")

    def test_rumus_menandai_nilai_yang_dibatasi(self):
        jarak = jelaskan(13.5, 4.6, 15000, 20000)["variabel"][0]
        self.assertEqual(jarak["himpunan"][0]["rumus"], "(10 − 13,500) / 10 = −0,350 → dibatasi menjadi 0,000")

    def test_nol_tidak_ditulis_negatif(self):
        self.assertEqual(angka(-0.0000001), "0,000")


if __name__ == "__main__":
    unittest.main()
