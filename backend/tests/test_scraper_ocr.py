"""Tes pembaca harga dari hasil OCR (tanpa menjalankan OCR). Jalankan dari backend/:  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper.ocr import cari_harga, nilai_harga  # noqa: E402


def k(x0, y0, teks, lebar=120, tinggi=20):
    return (x0, y0, x0 + lebar, y0 + tinggi, teks)


# Halaman "CLASSIC" menu Kaktus Coffee Place: Black = Americano, White = latte.
KAKTUS = [
    k(400, 20, "CLASSIC"),
    k(400, 60, "Mocha"), k(700, 60, "27K", 40),
    k(400, 90, "White"), k(700, 90, "25K", 40),
    k(400, 120, "Black"), k(700, 120, "23K", 40),
    k(400, 150, "Espresso"), k(700, 150, "16K", 40),
    k(400, 200, "FLAVOURED LATTE"), k(700, 200, "Regular", 60), k(780, 200, "Large", 50),
    k(400, 230, "Banana Caramel Latte"), k(700, 230, "31K", 40),
    k(400, 260, "Salted Caramel Latte"), k(700, 260, "29K", 40), k(780, 260, "33K", 40),
]


class NilaiHarga(unittest.TestCase):
    def test_bentuk_harga(self):
        self.assertEqual(nilai_harga("23K"), 23000)
        self.assertEqual(nilai_harga("23.000"), 23000)
        self.assertEqual(nilai_harga("Rp 18.000"), 18000)
        self.assertEqual(nilai_harga("18"), 18000)
        self.assertIsNone(nilai_harga("Regular"))
        self.assertIsNone(nilai_harga("2"))  # bukan harga kopi
        self.assertEqual(nilai_harga("12|14"), 12000)  # Regular|Large: ambil yang kecil
        self.assertEqual(nilai_harga("I8K"), 18000)  # OCR membaca angka 1 sebagai huruf I
        self.assertIsNone(nilai_harga("U60"))


class CariHarga(unittest.TestCase):
    def test_black_white_jadi_americano_latte(self):
        h = cari_harga([[], KAKTUS])
        self.assertEqual((h["americano"]["harga"], h["americano"]["foto_ke"]), (23000, 2))
        self.assertEqual(h["latte"]["harga"], 25000)  # tidak ada "Latte" polos, jadi pakai White

    def test_latte_berperisa_dilewati_dan_latte_polos_menang(self):
        foto = KAKTUS + [k(400, 300, "Caffe Latte"), k(700, 300, "28K", 40), k(780, 300, "32K", 40)]
        self.assertEqual(cari_harga([foto])["latte"]["harga"], 28000)  # kolom Regular, bukan Large/White

    def test_harga_di_teks_yang_sama_dan_termurah(self):
        foto1 = [k(10, 10, "Ice Americano 22k", 200)]
        foto2 = [k(10, 10, "Hot Americano"), k(300, 10, "20.000", 60)]
        h = cari_harga([foto1, foto2])
        self.assertEqual((h["americano"]["harga"], h["americano"]["foto_ke"]), (20000, 2))

    def test_titik_pengisi_dan_salah_ketik_menu(self):
        foto = [k(10, 10, "Americano ...12K", 260), k(10, 40, "Coffe Latte"), k(300, 40, "18k", 40)]
        h = cari_harga([foto])
        self.assertEqual((h["americano"]["harga"], h["latte"]["harga"]), (12000, 18000))

    def test_americano_didahulukan_dari_kopi_hitam(self):
        foto = [k(10, 10, "Kopi Hitam"), k(300, 10, "Rp 6k", 60), k(10, 40, "Americano"), k(300, 40, "18K", 40)]
        self.assertEqual(cari_harga([foto])["americano"]["harga"], 18000)
        self.assertEqual(cari_harga([foto[:2]])["americano"]["harga"], 6000)  # tanpa Americano: kopi hitam

    def test_varian_campuran_tidak_dihitung(self):
        foto = [k(10, 10, "Americano Lemon"), k(300, 10, "25K", 40), k(10, 40, "Peachy Black"), k(300, 40, "24K", 40)]
        self.assertIsNone(cari_harga([foto])["americano"])

    def test_tanpa_harga_sebaris_tidak_menebak(self):
        foto = [k(10, 10, "Americano"), k(300, 200, "25K", 40)]
        self.assertIsNone(cari_harga([foto])["americano"])


class HalamanKopi(unittest.TestCase):
    """Hanya halaman menu yang memuat Americano/Latte yang disimpan scraper."""

    def test_halaman_kopi_dipilih(self):
        makanan = [k(10, 10, "MAIN COURSE"), k(10, 40, "Beef Ramen"), k(300, 40, "43K", 40)]
        h = cari_harga([makanan, KAKTUS, makanan])
        self.assertEqual(h["foto_kopi"], [2])

    def test_satu_lembar_yang_memuat_americano_dan_latte(self):
        lembar1 = [k(10, 10, "Cafe Latte"), k(300, 10, "22K", 40), k(10, 40, "Nasi Goreng"), k(300, 40, "20K", 40)]
        lembar2 = [k(10, 10, "Americano"), k(300, 10, "18K", 40), k(10, 40, "Cafe Latte"), k(300, 40, "22K", 40)]
        lembar3 = [k(10, 10, "Ice Americano 15K", 200)]  # lebih murah, tapi Latte-nya tidak di lembar ini
        h = cari_harga([lembar1, lembar2, lembar3])
        self.assertEqual(h["foto_kopi"], [2])
        self.assertEqual((h["americano"]["harga"], h["latte"]["harga"]), (18000, 22000))

    def test_americano_tanpa_harga_tetap_halaman_kopi(self):
        h = cari_harga([[k(10, 10, "Americano")], [k(10, 10, "Nasi Goreng"), k(300, 10, "25K", 40)]])
        self.assertEqual(h["foto_kopi"], [1])
        self.assertIsNone(h["americano"])


class PangkasFoto(unittest.TestCase):
    def test_terapkan_harga_menyisakan_halaman_kopi(self):
        from scraper.peramban import terapkan_harga

        item = {}
        hasil = {"americano": {"harga": 23000, "foto_ke": 3, "varian": "tidak_jelas"}, "latte": None,
                 "pajak": "tidak_diketahui", "model": "uji", "foto_kopi": [3, 5]}
        terapkan_harga(item, [b"1", b"2", b"3", b"4", b"5"], hasil)
        self.assertEqual(item["_menu_foto"], [b"3", b"5"])
        self.assertEqual((item["harga_americano"], item["_sumber_americano"]), (23000, 1))

    def test_tanpa_halaman_kopi_tidak_ada_foto_menu(self):
        from scraper.peramban import terapkan_harga

        item = {}
        terapkan_harga(item, [b"1", b"2"], {"americano": None, "latte": None, "foto_kopi": []})
        self.assertEqual(item["_menu_foto"], [])
        self.assertTrue(item["_harga_dicoba"])


if __name__ == "__main__":
    unittest.main()
