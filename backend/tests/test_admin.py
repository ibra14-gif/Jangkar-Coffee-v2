"""Tes harga manual dari menu Admin. Jalankan dari folder backend/:  python -m unittest discover tests"""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import api  # noqa: E402
import layanan  # noqa: E402
from rekomendasi import muat_data  # noqa: E402

LINK = "https://www.google.com/maps/place/X/data=!4m7!3m6!1s0x1:0xa!8m2!3d-7.76!4d110.41"


def _xlsx(baris):
    buf = io.BytesIO()
    pd.DataFrame(baris).to_excel(buf, sheet_name="Data", index=False)
    buf.seek(0)
    return buf


class HargaManual(unittest.TestCase):
    def test_harga_manual_menggantikan_excel_dan_gemini(self):
        data = _xlsx([
            {"nama_maps": "A", "rating": 4.5, "lat": -7.76, "lng": 110.41, "link_maps": LINK, "harga_americano": 30000},
            {"nama_maps": "B", "rating": 4.5, "lat": -7.76, "lng": 110.41},
        ])
        df = muat_data(data, {"0x1:0xa": {"harga_americano": 18000.0, "harga_latte": 22000.0}})
        a = df[df["nama_maps"] == "A"].iloc[0]
        self.assertEqual((a["id"], a["harga_kopi"], a["harga_latte"], bool(a["harga_manual"])), ("0x1:0xa", 18000, 22000, True))
        self.assertEqual(a["link_tempat"], LINK)
        self.assertTrue(pd.isna(df[df["nama_maps"] == "B"].iloc[0]["harga_kopi"]))

    def test_simpan_baca_dan_hapus_csv(self):
        with tempfile.TemporaryDirectory() as d:
            berkas = Path(d) / "harga_manual.csv"
            layanan.simpan_harga_manual({"id": "0x1:0xa", "nama_maps": "A", "kabupaten": "K", "kecamatan": "C",
                                         "harga_americano": 18000, "harga_latte": None}, berkas)
            isi = layanan.baca_harga_manual(berkas)
            self.assertEqual((isi["0x1:0xa"]["harga_americano"], isi["0x1:0xa"]["harga_latte"]), (18000, None))
            layanan.simpan_harga_manual({"id": "0x1:0xa", "harga_americano": None, "harga_latte": None}, berkas)
            self.assertEqual(layanan.baca_harga_manual(berkas), {})

    def test_admin_tertutup_tanpa_mode_lokal(self):
        if layanan.ADMIN_AKTIF:
            self.skipTest("ADMIN_AKTIF menyala di lingkungan ini")
        c = TestClient(api.app)
        self.assertEqual(c.get("/api/admin/kafe").status_code, 403)
        self.assertEqual(c.post("/api/admin/harga", json={"id": "x", "harga_americano": 18000}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
