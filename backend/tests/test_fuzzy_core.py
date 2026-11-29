"""Tes inti fuzzy. Jalankan dari folder backend/:  python -m unittest discover tests"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fuzzy_core import RULES, haversine, keanggotaan_harga, keanggotaan_harga_pas, label_harga, label_rupiah, tsukamoto_tempat  # noqa: E402


class Haversine(unittest.TestCase):
    def test_titik_sama_nol(self):
        self.assertAlmostEqual(haversine(-7.76, 110.41, -7.76, 110.41), 0.0)

    def test_satu_derajat_lintang_sekitar_111_km(self):
        self.assertAlmostEqual(haversine(0, 110, 1, 110), 111.19, delta=0.1)


class KeanggotaanHarga(unittest.TestCase):
    def assertMu(self, got, want):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, delta=0.003)

    def test_cocok_dengan_excel_lama(self):
        self.assertMu(keanggotaan_harga(25000, 50000), (0.1334, 0.8666, 0.0))
        self.assertMu(keanggotaan_harga(0, 25000), (0.9667, 0.0333, 0.0))
        self.assertMu(keanggotaan_harga(50000, 75000), (0.0, 0.4, 0.6))
        self.assertMu(keanggotaan_harga(25000, 125000), (0.0334, 0.3167, 0.65))
        self.assertMu(keanggotaan_harga(250000, 250000), (0.0, 0.0, 1.0))

    def test_rp1_dianggap_nol(self):
        self.assertMu(keanggotaan_harga(1, 25000), keanggotaan_harga(0, 25000))

    def test_harga_kosong_dianggap_25_sampai_50(self):
        self.assertMu(keanggotaan_harga(float("nan"), float("nan")), keanggotaan_harga(25000, 50000))

    def test_jumlah_selalu_satu(self):
        for a, b in [(0, 25000), (25000, 50000), (50000, 150000), (75000, 225000)]:
            self.assertAlmostEqual(sum(keanggotaan_harga(a, b)), 1.0)

    def test_label(self):
        self.assertEqual(label_harga(25000, 50000), "Rp 25–50 rb")
        self.assertEqual(label_harga(0, 25000), "Rp 1–25 rb")
        self.assertEqual(label_harga(250000, 250000), "Rp 250 rb+")


class HargaAmericano(unittest.TestCase):
    """Murah penuh <= 80% rata-rata, mahal penuh >= 120% rata-rata, keduanya 0,5 di rata-rata."""

    def test_titik_titik_batas(self):
        self.assertEqual(keanggotaan_harga_pas(16000, 20000), (1.0, 0.0))
        self.assertEqual(keanggotaan_harga_pas(20000, 20000), (0.5, 0.5))
        self.assertEqual(keanggotaan_harga_pas(24000, 20000), (0.0, 1.0))

    def test_di_luar_batas_tetap_0_atau_1(self):
        self.assertEqual(keanggotaan_harga_pas(5000, 20000), (1.0, 0.0))
        self.assertEqual(keanggotaan_harga_pas(60000, 20000), (0.0, 1.0))

    def test_di_antara_batas(self):
        for harga, mahal in ((18000, 0.25), (22000, 0.75)):
            murah, hasil = keanggotaan_harga_pas(harga, 20000)
            self.assertAlmostEqual(hasil, mahal)
            self.assertAlmostEqual(murah, 1 - mahal)

    def test_label(self):
        self.assertEqual(label_rupiah(18000), "Rp 18.000")


def skor(jarak, rating, harga, hemat=True):
    """Skor akhir dengan rata-rata harga wilayah Rp 20.000."""
    return tsukamoto_tempat(jarak, rating, keanggotaan_harga_pas(harga, 20000)[1], hemat)[0]


class Tsukamoto(unittest.TestCase):
    def test_semua_baik_skor_100(self):
        self.assertAlmostEqual(skor(0, 5.0, 16000), 100.0)

    def test_yang_lebih_dekat_menang_walau_sama_sama_di_bawah_2_km(self):
        self.assertGreater(skor(0.2, 5.0, 16000), skor(1.8, 5.0, 16000))

    def test_semua_buruk_skor_0(self):
        self.assertAlmostEqual(skor(15, 4.0, 25000), 0.0)

    def test_satu_kriteria_buruk_skor_sepertiga(self):
        for jarak, rating, harga in ((15, 5.0, 16000), (0, 4.0, 16000), (0, 5.0, 25000)):
            self.assertAlmostEqual(skor(jarak, rating, harga), 100 / 3)

    def test_mode_hemat_menghukum_harga_mahal(self):
        self.assertLess(skor(0.5, 5.0, 25000, hemat=True), skor(0.5, 5.0, 25000, hemat=False))

    def test_mode_bebas_tidak_dipengaruhi_harga(self):
        self.assertEqual(skor(4, 4.6, 12000, hemat=False), skor(4, 4.6, 28000, hemat=False))

    def test_contoh_hitungan_manual(self):
        # jarak 4 km: dekat 0,6; rating 4,6: tinggi 0,5; mahal 0,5: cocok 0,5
        z, zs = tsukamoto_tempat(4, 4.6, 0.5)
        for alpha, zi in zs:
            self.assertAlmostEqual(alpha, 0.5)
            self.assertAlmostEqual(zi, 50.0)
        self.assertAlmostEqual(z, 50.0)

    def test_skor_dalam_0_sampai_100_dan_ada_enam_aturan(self):
        z, zs = tsukamoto_tempat(3, 4.5, 0.2)
        self.assertTrue(0 <= z <= 100)
        self.assertEqual((len(zs), len(RULES)), (6, 6))
        self.assertFalse(math.isnan(z))


class Monoton(unittest.TestCase):
    """Kafe yang lebih dekat, ratingnya lebih tinggi, atau lebih murah tidak boleh mendapat skor lebih rendah."""

    JARAK = [i / 2 for i in range(31)]
    RATING = [i / 10 for i in range(35, 51)]
    HARGA = list(range(12000, 28001, 500))

    def periksa(self, hemat):
        tabel = [[[skor(j, r, h, hemat) for h in self.HARGA] for r in self.RATING] for j in self.JARAK]
        for a, j in enumerate(self.JARAK):
            for b, r in enumerate(self.RATING):
                for c, h in enumerate(self.HARGA):
                    s, titik = tabel[a][b][c], f"jarak {j}, rating {r}, harga {h}"
                    if a:
                        self.assertLessEqual(s, tabel[a - 1][b][c] + 1e-9, titik)
                    if b:
                        self.assertGreaterEqual(s, tabel[a][b - 1][c] - 1e-9, titik)
                    if c:
                        self.assertLessEqual(s, tabel[a][b][c - 1] + 1e-9, titik)

    def test_mode_hemat(self):
        self.periksa(True)

    def test_mode_bebas(self):
        self.periksa(False)


if __name__ == "__main__":
    unittest.main()
