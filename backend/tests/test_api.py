"""Tes API: kasus yang sama dijalankan terhadap FastAPI (api.py) dan Flask (wsgi_flask.py).

Jalankan dari folder backend/:  python -m unittest discover tests  (butuh httpx dan flask, lihat requirements-dev.txt)
"""
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import api  # noqa: E402
import wsgi_flask  # noqa: E402

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
LOKASI = {"lat": "-7.76", "lng": "110.409"}
CONTOH = [
    {"nama_maps": "Dekat Murah", "rating": 4.9, "lat": -7.761, "lng": 110.410, "harga_americano": 15000,
     "kabupaten": "Kabupaten Sleman", "kecamatan": "Depok"},
    {"nama_maps": "Jauh Mahal", "rating": 4.9, "lat": -7.900, "lng": 110.600, "harga_americano": 35000,
     "kabupaten": "Kabupaten Bantul", "kecamatan": "Banguntapan"},
    {"nama_maps": "Dekat Rating Rendah", "rating": 3.5, "lat": -7.762, "lng": 110.411, "harga_americano": 22000,
     "kabupaten": "Kabupaten Sleman", "kecamatan": "Depok"},
]


def _xlsx(baris):
    buf = io.BytesIO()
    pd.DataFrame(baris).to_excel(buf, sheet_name="Data", index=False)
    return buf.getvalue()


class _Klien:
    """Bungkus klien tes supaya kasus yang sama jalan di kedua kerangka. Balas (status, json, header)."""

    def get(self, url):
        raise NotImplementedError

    def post(self, data, excel=None, foto=()):
        raise NotImplementedError


class _KlienFastAPI(_Klien):
    c = TestClient(api.app)

    def get(self, url):
        r = self.c.get(url)
        return r.status_code, r.json() if "json" in r.headers.get("content-type", "") else None, r.headers

    def post(self, data, excel=None, foto=()):
        files = []
        if excel is not None:
            files.append(("berkas", ("data.xlsx", excel, XLSX)))
        files += [("foto", f) for f in foto]
        r = self.c.post("/api/rekomendasi", data=data, files=files or None)
        return r.status_code, r.json(), r.headers


class _KlienFlask(_Klien):
    c = wsgi_flask.app.test_client()

    def get(self, url):
        r = self.c.get(url, headers={"Origin": "https://mnbls.github.io"})
        return r.status_code, r.get_json(silent=True), r.headers

    def post(self, data, excel=None, foto=()):
        isi = dict(data)
        if excel is not None:
            isi["berkas"] = (io.BytesIO(excel), "data.xlsx", XLSX)
        if foto:
            isi["foto"] = [(io.BytesIO(b), n, t) for n, b, t in foto]
        r = self.c.post("/api/rekomendasi", data=isi, content_type="multipart/form-data")
        return r.status_code, r.get_json(), r.headers


class _KasusApi:
    klien: _Klien

    def test_health(self):
        status, j, _ = self.klien.get("/api/health")
        self.assertEqual((status, j), (200, {"status": "ok"}))

    def test_meta_data_bawaan(self):
        status, j, _ = self.klien.get("/api/meta")
        self.assertEqual(status, 200)
        self.assertIn("tersedia", j)
        self.assertIn("wilayah", j)
        status, s, _ = self.klien.get("/api/scraper/status")
        self.assertEqual(status, 200)
        self.assertIn("aktif", s)

    def test_urutan_dan_bentuk_hasil(self):
        status, j, _ = self.klien.post({**LOKASI, "maks_km": "50"}, _xlsx(CONTOH))
        self.assertEqual(status, 200, j)
        self.assertEqual(j["jumlah"], 3)
        self.assertEqual(j["hasil"][0]["nama"], "Dekat Murah")
        skor = [h["skor"] for h in j["hasil"]]
        self.assertEqual(skor, sorted(skor, reverse=True))
        h = j["hasil"][0]
        self.assertEqual(h["peringkat"], 1)
        self.assertEqual(len(h["perhitungan"]["aturan"]), 6)
        self.assertAlmostEqual(h["perhitungan"]["z_akhir"], h["skor"])
        self.assertTrue(h["maps"].startswith("https://www.google.com/maps/search/"))
        self.assertIn("destination=", h["rute"])
        self.assertEqual(j["kecamatan_tersedia"], ["Banguntapan", "Depok"])
        self.assertEqual(h["perhitungan"]["harga"]["americano"], 15000)
        self.assertAlmostEqual(j["harga_rata_rata"], 24000)

    def test_simulasi_sama_dengan_skor_rekomendasi(self):
        _, j, _ = self.klien.post({**LOKASI, "maks_km": "50"}, _xlsx(CONTOH))
        h = j["hasil"][0]
        url = (f"/api/simulasi?jarak_km={h['jarak_km']}&rating={h['rating']}&harga={h['harga_americano']}"
               f"&rata={j['harga_rata_rata']}&hemat=true")
        status, s, _ = self.klien.get(url)
        self.assertEqual(status, 200, s)
        self.assertAlmostEqual(s["defuzzifikasi"]["z"], h["skor"])
        self.assertEqual([v["kunci"] for v in s["variabel"]], ["jarak", "rating", "harga"])
        self.assertEqual(len(s["aturan"]), 6)

    def test_simulasi_menolak_masukan_tidak_valid(self):
        for query in ("jarak_km=-1&rating=4.5&harga=18000&rata=20000", "jarak_km=1&rating=9&harga=18000&rata=20000",
                      "jarak_km=nan&rating=4.5&harga=18000&rata=20000", "jarak_km=1&rating=4.5&harga=18000"):
            status, _, _ = self.klien.get(f"/api/simulasi?{query}")
            self.assertEqual(status, 422, query)

    def test_hard_constraint_dihitung_per_syarat(self):
        data = _xlsx(CONTOH + [{"nama_maps": "Belum Ada Harga", "rating": 5.0, "lat": -7.7601, "lng": 110.409,
                                "kabupaten": "Kabupaten Sleman", "kecamatan": "Depok"}])
        _, j, _ = self.klien.post({**LOKASI, "maks_km": "5", "kabupaten": "Kabupaten Sleman"}, data)
        k = j["kendala"]
        langkah = {x["kunci"]: x for x in k["langkah"]}
        self.assertEqual(k["total"], 4)
        self.assertEqual((langkah["kabupaten"]["gugur"], langkah["kabupaten"]["tersisa"]), (1, 3))
        self.assertFalse(langkah["buka_24"]["aktif"])
        self.assertEqual(langkah["harga"]["gugur"], 1)
        self.assertEqual(langkah["harga"]["tersisa"], j["jumlah"])
        # Kafe di luar wilayah terpilih tidak dijadikan contoh.
        self.assertEqual(k["tersingkir"], [])

    def test_kafe_berskor_tinggi_bisa_gugur_oleh_hard_constraint(self):
        data = _xlsx([
            {**CONTOH[0], "buka_24_jam": "Tidak"},
            {**CONTOH[2], "buka_24_jam": "Ya"},
        ])
        _, j, _ = self.klien.post({**LOKASI, "hanya_24": "true"}, data)
        self.assertEqual([h["nama"] for h in j["hasil"]], ["Dekat Rating Rendah"])
        gugur = j["kendala"]["tersingkir"][0]
        self.assertEqual((gugur["nama"], gugur["alasan"]), ("Dekat Murah", ["tidak tercatat buka 24 jam"]))
        self.assertGreater(gugur["skor"], j["hasil"][0]["skor"])

    def test_minimal_jumlah_ulasan(self):
        data = _xlsx([
            {**CONTOH[0], "jumlah_ulasan": 49},
            {**CONTOH[2], "jumlah_ulasan": 50},
            {**CONTOH[0], "nama_maps": "Ulasan Tidak Tercatat"},
        ])
        _, semua, _ = self.klien.post(LOKASI, data)
        self.assertEqual(semua["jumlah"], 3)
        self.assertFalse(next(x for x in semua["kendala"]["langkah"] if x["kunci"] == "ulasan")["aktif"])
        _, j, _ = self.klien.post({**LOKASI, "min_ulasan": "50"}, data)
        # Tepat di batas lolos; kurang satu atau tidak tercatat gugur, setinggi apa pun skornya.
        self.assertEqual([h["nama"] for h in j["hasil"]], ["Dekat Rating Rendah"])
        langkah = next(x for x in j["kendala"]["langkah"] if x["kunci"] == "ulasan")
        self.assertEqual((langkah["aktif"], langkah["gugur"], langkah["tersisa"]), (True, 2, 1))
        gugur = j["kendala"]["tersingkir"][0]
        self.assertEqual(gugur["alasan"], ["ulasannya kurang dari 50 atau tidak tercatat"])
        self.assertGreater(gugur["skor"], j["hasil"][0]["skor"])

    def test_minimal_jumlah_ulasan_menolak_masukan_tidak_valid(self):
        for nilai in ("-1", "abc", "2000000"):
            status, _, _ = self.klien.post({**LOKASI, "min_ulasan": nilai}, _xlsx(CONTOH))
            self.assertEqual(status, 422, nilai)

    def test_filter_jarak(self):
        _, j, _ = self.klien.post({**LOKASI, "maks_km": "5"}, _xlsx(CONTOH))
        self.assertNotIn("Jauh Mahal", [h["nama"] for h in j["hasil"]])

    def test_mode_hemat_dan_bebas_beda_untuk_harga_mahal(self):
        # Rata-rata 30 rb: 40 rb >= 120% rata-rata, jadi mahal penuh.
        mahal = _xlsx([
            {"nama_maps": "Mahal", "rating": 5.0, "lat": -7.7601, "lng": 110.409, "harga_americano": 40000},
            {"nama_maps": "Murah", "rating": 5.0, "lat": -7.7602, "lng": 110.409, "harga_americano": 20000},
        ])
        _, hemat, _ = self.klien.post({**LOKASI, "hemat": "true"}, mahal)
        _, bebas, _ = self.klien.post({**LOKASI, "hemat": "false"}, mahal)
        skor = lambda j: next(h["skor"] for h in j["hasil"] if h["nama"] == "Mahal")  # noqa: E731
        self.assertEqual(next(h for h in hemat["hasil"] if h["nama"] == "Mahal")["perhitungan"]["fuzzifikasi"]["mahal"], 1.0)
        self.assertLess(skor(hemat), skor(bebas))

    def test_tanpa_harga_tampil_tapi_tidak_dirangking(self):
        data = _xlsx(CONTOH + [{"nama_maps": "Belum Ada Harga", "rating": 5.0, "lat": -7.7601, "lng": 110.409}])
        _, j, _ = self.klien.post({**LOKASI, "maks_km": "50"}, data)
        self.assertNotIn("Belum Ada Harga", [h["nama"] for h in j["hasil"]])
        self.assertEqual([h["nama"] for h in j["tanpa_harga"]], ["Belum Ada Harga"])
        self.assertEqual(j["jumlah_tanpa_harga"], 1)

    def test_americano_diisi_dari_latte_terdekat(self):
        data = _xlsx([
            {"nama_maps": "Lengkap", "rating": 4.8, "lat": -7.7601, "lng": 110.409, "harga_americano": 20000, "harga_latte": 25000},
            {"nama_maps": "Hanya Latte", "rating": 4.8, "lat": -7.7602, "lng": 110.409, "harga_latte": 26000},
        ])
        _, j, _ = self.klien.post(LOKASI, data)
        h = next(h for h in j["hasil"] if h["nama"] == "Hanya Latte")
        self.assertEqual((h["harga_americano"], h["harga_sumber"]), (20000, "latte"))
        self.assertIn("dari Latte", h["harga"])

    def test_filter_kabupaten_dan_rata_rata_per_wilayah(self):
        _, j, _ = self.klien.post({**LOKASI, "maks_km": "50", "kabupaten": "Kabupaten Sleman"}, _xlsx(CONTOH))
        self.assertEqual(sorted(h["nama"] for h in j["hasil"]), ["Dekat Murah", "Dekat Rating Rendah"])
        self.assertAlmostEqual(j["harga_rata_rata"], 18500)

    def test_pilihan_sendiri_tetap_kena_filter_jarak(self):
        _, semua, _ = self.klien.post({**LOKASI, "maks_km": "50"}, _xlsx(CONTOH))
        id_ = {h["nama"]: h["id"] for h in semua["hasil"]}
        pilih = {**LOKASI, "maks_km": "5", "pilihan": [id_["Jauh Mahal"], id_["Dekat Rating Rendah"]]}
        _, j, _ = self.klien.post(pilih, _xlsx(CONTOH))
        self.assertEqual([h["nama"] for h in j["hasil"]], ["Dekat Rating Rendah"])

    def test_kolom_kurang_ditolak(self):
        status, j, _ = self.klien.post(LOKASI, _xlsx([{"nama_maps": "X", "rating": 4}]))
        self.assertEqual(status, 400)
        self.assertIn("Kolom wajib", j["detail"])

    def test_bukan_excel_ditolak(self):
        status, _, _ = self.klien.post(LOKASI, b"bukan excel")
        self.assertEqual(status, 400)

    def test_koordinat_tidak_valid(self):
        status, j, _ = self.klien.post({"lat": "999", "lng": "0"}, _xlsx(CONTOH))
        self.assertEqual(status, 422)

    def test_foto_unggahan_jadi_data_uri(self):
        data = _xlsx([{**CONTOH[0], "foto": "a.jpg"}])
        _, j, _ = self.klien.post(LOKASI, data, foto=[("a.jpg", b"\xff\xd8\xff", "image/jpeg")])
        self.assertTrue(j["hasil"][0]["foto"].startswith("data:image/jpeg;base64,"))

    def test_foto_tidak_ada_jadi_null(self):
        _, j, _ = self.klien.post(LOKASI, _xlsx([{**CONTOH[0], "foto": "tidak-ada.jpg"}]))
        self.assertIsNone(j["hasil"][0]["foto"])


class ApiFastAPI(_KasusApi, unittest.TestCase):
    klien = _KlienFastAPI()


class ApiFlask(_KasusApi, unittest.TestCase):
    klien = _KlienFlask()

    def test_cors_dan_preflight(self):
        r = _KlienFlask.c.options("/api/rekomendasi", headers={"Origin": "https://mnbls.github.io", "Access-Control-Request-Method": "POST"})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(r.headers["Access-Control-Allow-Origin"], "*")

    def test_foto_tidak_bisa_keluar_folder(self):
        r = _KlienFlask.c.get("/foto/../api.py")
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
