"""Tes login admin, koreksi data, dan sinkronisasi, di FastAPI dan Flask, memakai folder data sementara.

Jalankan dari folder backend/:  python -m unittest discover tests
"""
import io
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import admin_layanan  # noqa: E402
import api  # noqa: E402
import layanan  # noqa: E402
import wsgi_flask  # noqa: E402
from auth_admin import Auth, buat_hash, cocok  # noqa: E402

SANDI = "rahasia-panjang-123"
LINK = "https://www.google.com/maps/place/A/data=!4m7!3m6!1s0x1:0xa!8m2!3d-7.76!4d110.41"
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64


def _xlsx(baris) -> bytes:
    buf = io.BytesIO()
    pd.DataFrame(baris).to_excel(buf, sheet_name="Data", index=False)
    return buf.getvalue()


DATA = [
    {"nama_maps": "Kafe A", "rating": 4.6, "lat": -7.76, "lng": 110.41, "link_maps": LINK, "harga_americano": 20000,
     "kecamatan": None, "kabupaten": "Kabupaten Sleman", "kategori": "Kafe"},
    {"nama_maps": "Laundry Salah", "rating": 4.9, "lat": -7.761, "lng": 110.411, "harga_americano": 18000,
     "kecamatan": "Depok", "kabupaten": "Kabupaten Sleman", "kategori": "Binatu"},
]


class _FolderSementara:
    """Arahkan layanan ke dua folder sementara (DATA_DIR yang bisa ditulis + folder repo) selama tes."""

    NAMA = ("FOLDER_DATA", "FOLDER_REPO", "FOLDER_FOTO", "BERKAS_HARGA_MANUAL", "BERKAS_KOREKSI", "_FOLDER_BACA", "BERKAS_BAWAAN")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        akar = Path(self._tmp.name)
        self.data, self.repo = akar / "data", akar / "repo"
        self.repo.mkdir()
        (self.repo / "kafe.xlsx").write_bytes(_xlsx(DATA))
        self._lama = {n: getattr(layanan, n) for n in self.NAMA}
        layanan.FOLDER_DATA, layanan.FOLDER_REPO = self.data, self.repo
        layanan.FOLDER_FOTO = self.data / "foto"
        layanan.BERKAS_HARGA_MANUAL, layanan.BERKAS_KOREKSI = self.data / "harga_manual.csv", self.data / "koreksi.csv"
        layanan._FOLDER_BACA = [self.data, self.repo]
        layanan.BERKAS_BAWAAN = [f / n for n in layanan.NAMA_BAWAAN for f in layanan._FOLDER_BACA]
        self._auth = admin_layanan.auth
        admin_layanan.auth = Auth(buat_hash(SANDI, iterasi=1000))
        layanan.muat_ulang()

    def tearDown(self):
        for n, v in self._lama.items():
            setattr(layanan, n, v)
        admin_layanan.auth = self._auth
        layanan.muat_ulang()
        self._tmp.cleanup()


class Hash(unittest.TestCase):
    def test_hash_dan_cocok(self):
        h = buat_hash("abc-defghij", iterasi=1000)
        self.assertTrue(h.startswith("pbkdf2_sha256$1000$"))
        self.assertTrue(cocok("abc-defghij", h))
        self.assertFalse(cocok("salah", h))
        self.assertFalse(cocok("abc-defghij", "rusak"))

    def test_token_kedaluwarsa_dan_dipalsukan(self):
        a = Auth(buat_hash(SANDI, iterasi=1000))
        t = a.login(SANDI)["token"]
        self.assertTrue(a.periksa(t))
        habis, acak, tanda = t.split(".")
        self.assertFalse(a.periksa(f"{int(time.time()) + 99999}.{acak}.{tanda}"))  # ubah waktu → tanda tangan salah
        self.assertFalse(a.periksa(f"{habis}.{acak}.{'0' * 64}"))
        self.assertFalse(Auth(buat_hash("password-lain-xyz", iterasi=1000)).periksa(t))  # ganti password → sesi batal


class _KasusAdmin(_FolderSementara):
    def login(self):
        status, j = self.kirim("POST", "/api/admin/login", json={"password": SANDI})
        self.assertEqual(status, 200, j)
        return {"Authorization": f"Bearer {j['token']}"}

    def test_tanpa_login_ditolak(self):
        for url in ("/api/admin/kafe", "/api/admin/sinkron", "/api/admin/sesi"):
            self.assertEqual(self.kirim("GET", url)[0], 401, url)
        self.assertEqual(self.kirim("GET", "/api/admin/kafe", headers={"Authorization": "Bearer palsu"})[0], 401)

    def test_password_salah_dan_batas_percobaan(self):
        for _ in range(5):
            self.assertEqual(self.kirim("POST", "/api/admin/login", json={"password": "salah"})[0], 401)
        status, j = self.kirim("POST", "/api/admin/login", json={"password": SANDI})
        self.assertEqual(status, 429)
        self.assertIn("Terlalu banyak", j["detail"])

    def test_status_menandai_login(self):
        _, j = self.kirim("GET", "/api/scraper/status")
        self.assertTrue(j["admin"])
        self.assertTrue(j["login"])

    def test_koreksi_dan_sembunyikan(self):
        h = self.login()
        _, d = self.kirim("GET", "/api/admin/kafe?status=semua", headers=h)
        self.assertEqual(d["jumlah"], 2)
        a = next(k for k in d["kafe"] if k["nama"] == "Kafe A")
        laundry = next(k for k in d["kafe"] if k["nama"] == "Laundry Salah")
        status, j = self.kirim("POST", "/api/admin/koreksi", json={"id": a["id"], "ubah": {"kecamatan": "Depok", "rating": "4,8"}}, headers=h)
        self.assertEqual(status, 200, j)
        self.assertEqual(self.kirim("POST", "/api/admin/koreksi", json={"id": laundry["id"], "ubah": {"sembunyikan": "1"}}, headers=h)[0], 200)
        # Rekomendasi publik: koreksi dipakai, kafe tersembunyi hilang.
        _, r = self.kirim("POST", "/api/rekomendasi", data={"lat": "-7.76", "lng": "110.41"})
        self.assertEqual([k["nama"] for k in r["hasil"]], ["Kafe A"])
        self.assertEqual((r["hasil"][0]["kecamatan"], r["hasil"][0]["rating"]), ("Depok", 4.8))
        # Admin masih melihatnya, ditandai.
        _, d = self.kirim("GET", "/api/admin/kafe?status=tersembunyi", headers=h)
        self.assertEqual([k["nama"] for k in d["kafe"]], ["Laundry Salah"])
        # Disimpan di DATA_DIR, bukan di folder repo.
        self.assertTrue((self.data / "koreksi.csv").is_file())
        self.assertFalse((self.repo / "koreksi.csv").exists())
        # Reset mengembalikan data scraping.
        self.kirim("POST", "/api/admin/koreksi", json={"id": laundry["id"], "ubah": {"reset": True}}, headers=h)
        _, r = self.kirim("POST", "/api/rekomendasi", data={"lat": "-7.76", "lng": "110.41"})
        self.assertEqual(len(r["hasil"]), 2)

    def test_koreksi_tidak_valid(self):
        h = self.login()
        _, d = self.kirim("GET", "/api/admin/kafe?status=semua", headers=h)
        status, j = self.kirim("POST", "/api/admin/koreksi", json={"id": d["kafe"][0]["id"], "ubah": {"rating": "9"}}, headers=h)
        self.assertEqual(status, 422)
        self.assertEqual(self.kirim("POST", "/api/admin/koreksi", json={"id": "tidak-ada", "ubah": {}}, headers=h)[0], 404)

    def test_sinkron_data_csv_foto_dan_unduh(self):
        h = self.login()
        _, s = self.kirim("GET", "/api/admin/sinkron", headers=h)
        self.assertEqual((s["data"]["nama"], s["data"]["jumlah_kafe"]), ("kafe.xlsx", 2))
        # Data induk baru dari laptop
        baru = _xlsx(DATA + [{"nama_maps": "Kafe C", "rating": 4.7, "lat": -7.77, "lng": 110.42, "harga_americano": 22000}])
        status, j = self.kirim("POST", "/api/admin/sinkron/data", files={"berkas": ("kafe.xlsx", baru)}, headers=h)
        self.assertEqual((status, j.get("jumlah_kafe")), (200, 3), j)
        self.assertTrue((self.data / "kafe.xlsx").is_file())
        self.assertEqual(self.kirim("POST", "/api/admin/sinkron/data", files={"berkas": ("kafe.xlsx", b"bukan excel")}, headers=h)[0], 400)
        # CSV: gabung, yang terbaru menang
        _, d = self.kirim("GET", "/api/admin/kafe?status=semua", headers=h)
        id_a = next(k["id"] for k in d["kafe"] if k["nama"] == "Kafe A")
        self.kirim("POST", "/api/admin/harga", json={"id": id_a, "harga_americano": 15000, "harga_latte": None}, headers=h)
        lama = f"id,harga_americano,harga_latte,diperbarui\n{id_a},99000,,2000-01-01 00:00:00\nzz,17000,,2099-01-01 00:00:00\n"
        status, j = self.kirim("POST", "/api/admin/sinkron/csv", files={"berkas": ("harga_manual.csv", lama.encode())}, headers=h)
        self.assertEqual(status, 200, j)
        self.assertIn("15000", j["isi"])
        self.assertNotIn("99000", j["isi"])
        self.assertIn("zz,", j["isi"])
        self.assertEqual(self.kirim("POST", "/api/admin/sinkron/csv", files={"berkas": ("lain.csv", b"id\n")}, headers=h)[0], 400)
        # Foto: hanya gambar sungguhan dengan nama aman
        files = [("foto", ("a.jpg", JPEG)), ("foto", ("../jahat.jpg", JPEG)), ("foto", ("b.jpg", b"bukan gambar"))]
        status, j = self.kirim("POST", "/api/admin/sinkron/foto", files=files, headers=h)
        self.assertEqual(status, 200, j)
        self.assertEqual(sorted(j["tersimpan"]), ["a.jpg", "jahat.jpg"])  # nama dipangkas ke nama berkas saja
        self.assertEqual(j["dilewati"], ["b.jpg"])
        self.assertEqual(self.kirim("GET", "/foto/a.jpg")[0], 200)
        # Unduh
        status, isi = self.kirim("GET", "/api/admin/sinkron/unduh/harga_manual.csv", headers=h, mentah=True)
        self.assertEqual(status, 200)
        self.assertIn(b"15000", isi)
        self.assertEqual(self.kirim("GET", "/api/admin/sinkron/unduh/rahasia.txt", headers=h)[0], 404)


class AdminFastAPI(_KasusAdmin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.c = TestClient(api.app)

    def kirim(self, metode, url, json=None, data=None, files=None, headers=None, mentah=False):
        r = self.c.request(metode, url, json=json, data=data, files=files, headers=headers)
        if mentah:
            return r.status_code, r.content
        return r.status_code, r.json() if "json" in r.headers.get("content-type", "") else None


class AdminFlask(_KasusAdmin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.c = wsgi_flask.app.test_client()

    def kirim(self, metode, url, json=None, data=None, files=None, headers=None, mentah=False):
        if files is not None:
            isi = dict(data or {})
            for k, (n, b) in (files.items() if isinstance(files, dict) else files):
                isi.setdefault(k, []).append((io.BytesIO(b), n))
            r = self.c.open(url, method=metode, data=isi, headers=headers, content_type="multipart/form-data")
        elif data is not None:
            r = self.c.open(url, method=metode, data=data, headers=headers, content_type="multipart/form-data")
        else:
            r = self.c.open(url, method=metode, json=json, headers=headers)
        if mentah:
            return r.status_code, r.data
        return r.status_code, r.get_json(silent=True)


if __name__ == "__main__":
    unittest.main()
