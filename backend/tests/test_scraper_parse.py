"""Tes fungsi murni scraper. Jalankan dari folder backend/:  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper.parse import (  # noqa: E402
    buat_kueri, cocok_wilayah, kunci_tema, kunci_tempat, jarak_km, nama_hasil, parse_harga, parse_jam,
    parse_koordinat, parse_makan_di_tempat, parse_rating, parse_wilayah, url_cari, zoom_untuk_radius,
)


class Harga(unittest.TestCase):
    def test_rentang_ribuan(self):
        self.assertEqual(parse_harga("Rp 20-40 rb"), (20000, 40000))
        self.assertEqual(parse_harga("Rp 25.000–50.000"), (25000, 50000))

    def test_kategori_termurah_jadi_nol(self):
        self.assertEqual(parse_harga("Rp 1–25.000 Kedai Kopi"), (0, 25000))

    def test_huruf_k_dari_kata_berikutnya_bukan_satuan(self):
        self.assertEqual(parse_harga("Rp 25.000–50.000 Kafe"), (25000, 50000))

    def test_satu_harga_dan_kosong(self):
        self.assertEqual(parse_harga("Rp 100 rb+"), (100000, 100000))
        self.assertEqual(parse_harga("tidak ada"), (None, None))


class Rating(unittest.TestCase):
    def test_rating_dan_ulasan(self):
        self.assertEqual(parse_rating("4,8 (713)"), (4.8, 713))
        self.assertEqual(parse_rating("4,7(3.985)"), (4.7, 3985))
        self.assertEqual(parse_rating(""), (None, None))


class Koordinat(unittest.TestCase):
    URL = "https://www.google.com/maps/place/X/data=!4m7!3m6!1s0x2e7a590025ba99b1:0xb6bfda6afd56d664!8m2!3d-7.7338653!4d110.3891615!16s"

    def test_koordinat_dan_kunci(self):
        self.assertEqual(parse_koordinat(self.URL), (-7.7338653, 110.3891615))
        self.assertEqual(kunci_tempat(self.URL), "0x2e7a590025ba99b1:0xb6bfda6afd56d664")

    def test_jarak_dan_zoom(self):
        self.assertAlmostEqual(jarak_km(-7.797, 110.37, -7.575, 110.824), 55.8, delta=0.2)
        self.assertEqual(zoom_untuk_radius(3, -7.7), 14.5)


class Jam(unittest.TestCase):
    def test_lewat_tengah_malam_dan_24_jam(self):
        per_hari, buka24, _ = parse_jam([
            {"hari": "Senin", "items": ["08.00–02.00"]},
            {"hari": "Selasa", "items": ["Buka 24 jam"]},
        ])
        self.assertAlmostEqual(per_hari["Senin"]["buka"], 8 / 24)
        self.assertAlmostEqual(per_hari["Senin"]["tutup"], 1 + 2 / 24)
        self.assertEqual(buka24, "Tidak")
        self.assertIsNone(per_hari["Rabu"]["buka"])

    def test_semua_24_jam(self):
        _, buka24, _ = parse_jam([{"hari": h, "items": ["Buka 24 jam"]} for h in ["Senin", "Selasa"]])
        self.assertEqual(buka24, "Ya")


class Wilayah(unittest.TestCase):
    def test_format_indonesia(self):
        self.assertEqual(parse_wilayah("Jl. X, Kec. Ceper, Kabupaten Klaten, Jawa Tengah 57465"), ("Ceper", "Kabupaten Klaten"))
        self.assertEqual(parse_wilayah("Jl.Wachid Hasyim no.14,Kec.Depok,Kab.Sleman, DIY 55283"), ("Depok", "Kabupaten Sleman"))

    def test_format_inggris(self):
        self.assertEqual(
            parse_wilayah("Pakuwon Mall, Condong Catur, Depok, Sleman Regency, Special Region of Yogyakarta 55281"),
            ("Depok", "Kabupaten Sleman"),
        )
        self.assertEqual(parse_wilayah("Jl. Melati No.14, Purwosari, Laweyan, Surakarta City, Central Java 57142"),
                         ("Laweyan", "Kota Surakarta"))

    def test_kotagede_bukan_kota(self):
        self.assertEqual(parse_wilayah("Jl. Kemasan, Kotagede, Yogyakarta"), ("", ""))

    def test_cocok(self):
        self.assertEqual(cocok_wilayah("Depok", "Kabupaten Sleman", "depok", "Sleman"), "Ya")
        self.assertEqual(cocok_wilayah("Depok", "Kota Depok", "depok", "Sleman"), "Tidak")
        self.assertEqual(cocok_wilayah("", "", "Depok", ""), "Tidak diketahui")


class Lainnya(unittest.TestCase):
    def test_makan_di_tempat(self):
        self.assertEqual(parse_makan_di_tempat(["Melayani makan di tempat"]), "Ya")
        self.assertEqual(parse_makan_di_tempat(["Tidak melayani makan di tempat"]), "Tidak")
        self.assertEqual(parse_makan_di_tempat([]), "Tidak diketahui")

    def test_kueri_dan_url(self):
        self.assertEqual(buat_kueri("kafe", "Ceper", "Klaten", "Tegalrejo"), "kafe Desa Tegalrejo Kecamatan Ceper Klaten")
        self.assertEqual(url_cari("kafe", (-7.7, 110.3), 3), "https://www.google.com/maps/search/kafe/@-7.7,110.3,14.5z?hl=id")

    def test_nama_hasil_dan_tema(self):
        self.assertEqual(nama_hasil("", "Ceper", "Klaten"), "kafe-ceper-klaten")
        self.assertEqual(nama_hasil(lokasi=(1, 2), radius_km=3), "kafe-sekitar-3km")
        self.assertEqual(kunci_tema("cafe untuk nugas"), "tema_untuk_nugas")


if __name__ == "__main__":
    unittest.main()
