"""Logika API tanpa kerangka web: dipakai bersama oleh api.py (FastAPI, lokal) dan wsgi_flask.py (Flask, PythonAnywhere).

Semua perhitungan fuzzy tetap di rekomendasi.py dan fuzzy_core.py.
"""
import base64
import csv
import io
import os
import threading
import time
from functools import lru_cache
from pathlib import Path

import openpyxl  # noqa: F401  diimpor sekali di awal; impor bersamaan dari dua thread (pandas.read_excel) bisa gagal
import pandas as pd

from fuzzy_core import label_rupiah
from penjelasan import jelaskan
from rekomendasi import (
    KOLOM_KOREKSI, KOREKSI_ANGKA, TIDAK_DIKETAHUI, DataTidakValid, hitung, link_rute, muat_data, rata_harga, rincian,
    ringkasan_kendala, saring, saring_wilayah, syarat_tegas,
)

BASE = Path(__file__).parent
FOLDER_REPO = BASE / "data"  # data yang ikut git
# DATA_DIR: folder yang boleh ditulis (koreksi admin, hasil sinkronisasi). Di server sebaiknya di luar folder repo
# supaya `git pull` tidak bentrok. Berkas yang tidak ada di DATA_DIR dibaca dari folder repo.
FOLDER_DATA = Path(os.getenv("DATA_DIR", FOLDER_REPO))
FOLDER_FOTO = FOLDER_DATA / "foto"
FOLDER_MENU = FOLDER_DATA / "menu"  # foto menu (dari Gemini atau diambil lewat menu Admin), hanya di laptop
BERKAS_HARGA_MANUAL = FOLDER_DATA / "harga_manual.csv"
BERKAS_KOREKSI = FOLDER_DATA / "koreksi.csv"
_FOLDER_BACA = list(dict.fromkeys([FOLDER_DATA, FOLDER_REPO]))  # urutan prioritas, tanpa duplikat
# Data induk (semua kafe hasil scraping, dibuat `python -m scraper gabung`) dulu, lalu data contoh lama.
NAMA_BAWAAN = ["kafe.xlsx", "coffee-depok-sleman.xlsx", "coffee-sleman-harga.xlsx"]
BERKAS_BAWAAN = [f / n for n in NAMA_BAWAAN for f in _FOLDER_BACA]


def cari_foto(nama: str) -> Path | None:
    """Path foto kafe di DATA_DIR atau folder repo; None bila tidak ada atau nama tidak aman."""
    if not nama or "/" in nama or "\\" in nama or nama.startswith("."):
        return None
    return next((f / "foto" / nama for f in _FOLDER_BACA if (f / "foto" / nama).is_file()), None)

MAKS_EXCEL = 10 * 1024 * 1024
MAKS_FOTO = 5 * 1024 * 1024
MAKS_JUMLAH_FOTO = 40
MAKS_HASIL = 30
MAKS_TANPA_HARGA = 100
TIPE_FOTO = {"image/jpeg", "image/png", "image/webp"}
JENIS = ["Kedai Kopi", "Kafe", "Lainnya"]
# Menu Scraping dan Admin hanya untuk laptop sendiri (butuh Chrome terlihat, profil login Google, dan akses tulis
# ke folder data): SCRAPER_AKTIF=1. Admin saja (tanpa scraping): ADMIN_AKTIF=1.
SCRAPER_AKTIF = os.getenv("SCRAPER_AKTIF") == "1"
ADMIN_AKTIF = SCRAPER_AKTIF or os.getenv("ADMIN_AKTIF") == "1"

# CORS_ORIGINS="https://situs-kamu.github.io,http://localhost:5174" untuk membatasi; bawaan: semua asal (tanpa cookie).
ASAL_CORS = [a.strip() for a in os.getenv("CORS_ORIGINS", "*").split(",") if a.strip()]


class GalatLayanan(Exception):
    """Galat yang dikirim ke klien sebagai {"detail": pesan} dengan kode HTTP `status`."""

    def __init__(self, status: int, pesan: str):
        super().__init__(pesan)
        self.status = status
        self.pesan = pesan


_kunci_data = threading.Lock()


def data_bawaan(mentah=False):
    """SPK memakai sheet Data (kafe lengkap). Admin memakai `mentah=True`: sheet "Data Mentah" berisi semua kafe,
    termasuk yang harganya belum ada (bila berkas tidak punya sheet itu, sheet Data dipakai)."""
    # Permintaan pertama sering datang bersamaan (meta + rekomendasi): muat satu kali saja, bergantian.
    with _kunci_data:
        return _data_bawaan(mentah)


@lru_cache(maxsize=2)
def _data_bawaan(mentah=False):
    # Berkas bernama tetap dulu; bila DATA_DIR menunjuk folder hasil scraper (data/hasil/<nama>), pakai .xlsx di dalamnya.
    berkas = berkas_data_aktif()
    if berkas is None:
        return None, None
    sheet = "Data"
    if mentah:
        wb = openpyxl.load_workbook(berkas, read_only=True)
        sheet = "Data Mentah" if "Data Mentah" in wb.sheetnames else "Data"
        wb.close()
    return berkas.name, muat_data(berkas, baca_harga_manual(), sheet, baca_koreksi(), sertakan_tersembunyi=mentah)


def berkas_data_aktif() -> Path | None:
    """Berkas Excel yang sedang dipakai (untuk sinkronisasi)."""
    lain = sorted(FOLDER_DATA.glob("*.xlsx")) if FOLDER_DATA.is_dir() else []
    return next((b for b in [*BERKAS_BAWAAN, *lain] if b.is_file() and not b.name.startswith("~$")), None)


# ---------- Harga manual dari menu Admin ----------
# Disimpan terpisah dari data induk supaya tidak tertimpa saat data induk disusun ulang oleh scraper, dan ikut git
# sehingga server online memakai harga yang sama.

KOLOM_MANUAL = ["id", "nama_maps", "kabupaten", "kecamatan", "harga_americano", "harga_latte", "diperbarui"]


def _angka_atau_none(v):
    try:
        x = float(str(v).replace(".", "").replace(",", ".")) if str(v).strip() else None
    except ValueError:
        return None
    return x if x is None or x > 0 else None


def _waktu() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def baca_csv(berkas: Path) -> dict:
    """{id: baris mentah (teks)} dari satu CSV koreksi/harga. Termasuk baris "hapus" (nilai kosong)."""
    if not berkas.is_file():
        return {}
    with berkas.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r.get("id")}


def gabung_csv(*kumpulan: dict) -> dict:
    """Gabungkan beberapa {id: baris}: untuk id yang sama, baris dengan `diperbarui` terbaru menang."""
    hasil = {}
    for kumpul in kumpulan:
        for id_, r in kumpul.items():
            lama = hasil.get(id_)
            if lama is None or str(r.get("diperbarui") or "") >= str(lama.get("diperbarui") or ""):
                hasil[id_] = r
    return hasil


def tulis_csv(berkas: Path, kolom: list, semua: dict):
    """Tulis CSV secara atomik (berkas sementara lalu diganti) supaya pembaca tidak melihat berkas setengah jadi."""
    berkas.parent.mkdir(parents=True, exist_ok=True)
    sementara = berkas.with_suffix(berkas.suffix + ".tmp")
    with sementara.open("w", encoding="utf-8", newline="") as f:
        tulis = csv.DictWriter(f, fieldnames=kolom, extrasaction="ignore")
        tulis.writeheader()
        for r in sorted(semua.values(), key=lambda x: (str(x.get("kabupaten")), str(x.get("nama_maps")), x["id"])):
            tulis.writerow({k: "" if r.get(k) is None else r.get(k) for k in kolom})
    os.replace(sementara, berkas)


def _csv_semua(nama: str, berkas: Path = None) -> dict:
    """Isi gabungan CSV `nama` dari folder repo dan DATA_DIR (atau satu berkas bila `berkas` diberikan)."""
    if berkas is not None:
        return baca_csv(berkas)
    return gabung_csv(*(baca_csv(f / nama) for f in reversed(_FOLDER_BACA)))


def baca_harga_manual(berkas: Path = None) -> dict:
    """{id: baris} harga manual yang berlaku (baris tanpa harga = sudah dihapus admin, dilewati)."""
    hasil = {}
    for id_, r in _csv_semua("harga_manual.csv", berkas).items():
        a, lt = _angka_atau_none(r.get("harga_americano")), _angka_atau_none(r.get("harga_latte"))
        if a is not None or lt is not None:
            hasil[id_] = {**r, "harga_americano": a, "harga_latte": lt}
    return hasil


def simpan_harga_manual(baris: dict, berkas: Path = None):
    """Tambah/ganti satu kafe. Americano dan Latte keduanya kosong = hapus harga manual kafe itu (disimpan sebagai
    baris kosong bertanggal, supaya penghapusan ikut tersinkron dan tidak dihidupkan lagi oleh salinan lama)."""
    tujuan = berkas or BERKAS_HARGA_MANUAL
    semua = _csv_semua("harga_manual.csv", berkas)
    semua[baris["id"]] = {
        **baris, "diperbarui": _waktu(),
        **{k: "" if baris.get(k) is None else int(baris[k]) for k in ("harga_americano", "harga_latte")},
    }
    tulis_csv(tujuan, KOLOM_MANUAL, semua)


# ---------- Koreksi data scraping dari menu Admin ----------

KOLOM_KOREKSI_CSV = ["id", *KOLOM_KOREKSI, "diperbarui"]


def baca_koreksi(berkas: Path = None) -> dict:
    """{id: {kolom: nilai}} koreksi yang berlaku (kolom kosong = pakai data scraping)."""
    return {id_: r for id_, r in _csv_semua("koreksi.csv", berkas).items()
            if any(str(r.get(k) or "").strip() for k in KOLOM_KOREKSI)}


def simpan_koreksi(id_: str, ubah: dict, berkas: Path = None) -> dict:
    """Gabungkan `ubah` ({kolom: nilai}) ke koreksi kafe `id_`. Nilai "" menghapus koreksi kolom itu.
    `ubah = {"reset": True}` menghapus semua koreksi kafe ini."""
    _, df = data_bawaan(mentah=True)
    baris = df[df["id"] == id_] if df is not None else None
    if baris is None or not len(baris):
        raise GalatLayanan(404, "Kafe tidak ditemukan di data induk.")
    semua = _csv_semua("koreksi.csv", berkas)
    lama = {k: v for k, v in (semua.get(id_) or {}).items() if k in KOLOM_KOREKSI}
    if ubah.get("reset"):
        baru = {}
    else:
        baru = dict(lama)
        for kolom, v in ubah.items():
            if kolom not in KOLOM_KOREKSI:
                continue
            baru[kolom] = _periksa_kolom(kolom, v)
    semua[id_] = {"id": id_, **{k: baru.get(k, "") for k in KOLOM_KOREKSI}, "diperbarui": _waktu()}
    tulis_csv(berkas or BERKAS_KOREKSI, KOLOM_KOREKSI_CSV, semua)
    muat_ulang()
    return {"id": id_, "koreksi": {k: v for k, v in baru.items() if str(v).strip()}}


def _periksa_kolom(kolom: str, v) -> str:
    teks = "" if v is None else str(v).strip()
    if teks == "":
        return ""
    if kolom == "sembunyikan":
        return "1" if teks.lower() in ("1", "ya", "true") else ""
    if kolom in KOREKSI_ANGKA:
        try:
            x = float(teks.replace(",", "."))
        except ValueError:
            raise GalatLayanan(422, f"{kolom} harus angka.") from None
        batas = {"rating": (1, 5), "lat": (-90, 90), "lng": (-180, 180)}[kolom]
        if not batas[0] <= x <= batas[1]:
            raise GalatLayanan(422, f"{kolom} harus antara {batas[0]} dan {batas[1]}.")
        return str(x)
    if kolom == "buka_24_jam" and teks not in ("Ya", "Tidak"):
        raise GalatLayanan(422, "buka_24_jam harus Ya atau Tidak.")
    if len(teks) > 200:
        raise GalatLayanan(422, f"{kolom} terlalu panjang (maksimal 200 karakter).")
    return teks


def muat_ulang():
    """Dipanggil setelah scraping memperbarui data induk."""
    with _kunci_data:
        _data_bawaan.cache_clear()


def ambil_data(berkas):
    """`berkas` = (nama, isi bytes) dari unggahan, atau None untuk data bawaan."""
    if berkas is not None and berkas[0]:
        nama, isi = berkas
        if len(isi) > MAKS_EXCEL:
            raise GalatLayanan(413, "File Excel terlalu besar (maksimal 10 MB).")
        try:
            return nama, muat_data(io.BytesIO(isi))
        except DataTidakValid as e:
            raise GalatLayanan(400, str(e)) from e
        except Exception as e:  # file rusak / bukan xlsx
            raise GalatLayanan(400, "File tidak bisa dibaca. Pastikan formatnya .xlsx.") from e
    nama, df = data_bawaan()
    if df is None:
        raise GalatLayanan(404, "Belum ada data. Unggah file Excel hasil scraping.")
    return nama, df


def foto_unggahan(daftar) -> dict:
    """`daftar` = [(nama, tipe, isi bytes)] → {nama: data-URI}. Yang bukan gambar atau terlalu besar dilewati."""
    hasil = {}
    for nama, tipe, isi in daftar[:MAKS_JUMLAH_FOTO]:
        if not nama or tipe not in TIPE_FOTO or len(isi) > MAKS_FOTO:
            continue
        hasil[nama] = f"data:{tipe};base64," + base64.b64encode(isi).decode()
    return hasil


def url_foto(nama, unggahan: dict):
    if not isinstance(nama, str) or not nama.strip():
        return None
    nama = nama.strip()
    if nama.startswith(("http://", "https://")):
        return nama
    if nama in unggahan:
        return unggahan[nama]
    return f"/foto/{nama}" if cari_foto(nama) else None


def _bulat(v):
    return None if v is None or v != v else int(v)


def daftar_wilayah(df: pd.DataFrame) -> list:
    """[{kabupaten, jumlah, berharga, kecamatan: [{nama, jumlah}]}], kabupaten terbanyak dulu; 'Tidak diketahui' terakhir."""
    hasil = []
    for kab, g in df.groupby("kabupaten"):
        kec = g["kecamatan"].value_counts()
        hasil.append({
            "kabupaten": kab,
            "jumlah": int(len(g)),
            "berharga": int(g["harga_kopi"].notna().sum()),
            "pusat": {"lat": float(g["lat"].median()), "lng": float(g["lng"].median())},
            "kecamatan": [{"nama": k, "jumlah": int(n)} for k, n in sorted(kec.items())],
        })
    return sorted(hasil, key=lambda w: (w["kabupaten"] == TIDAK_DIKETAHUI, -w["jumlah"]))


def daftar_kafe(df: pd.DataFrame) -> list:
    """Semua kafe secara ringkas, untuk mode 'Bandingkan pilihan saya'."""
    return [
        {"id": r.id, "nama": r.nama_maps, "kabupaten": r.kabupaten, "kecamatan": r.kecamatan, "berharga": bool(pd.notna(r.harga_kopi))}
        for r in df.sort_values("nama_maps").itertuples()
    ]


def ringkasan_meta() -> dict:
    """Ringkasan data bawaan: pilihan wilayah, daftar kafe, titik awal peta, dan apakah menu Scraping tersedia."""
    nama, df = data_bawaan()
    if df is None:
        return {"tersedia": False, "sumber": None, "jumlah": 0, "kecamatan": [], "jenis": JENIS, "pusat": None,
                "wilayah": [], "kafe": [], "scraper": SCRAPER_AKTIF, "admin": ADMIN_AKTIF}
    return {
        "tersedia": True,
        "sumber": nama,
        "jumlah": int(len(df)),
        "berharga": int(df["harga_kopi"].notna().sum()),
        "kecamatan": sorted(df["kecamatan"].unique().tolist()),
        "jenis": JENIS,
        "pusat": {"lat": float(df["lat"].mean()), "lng": float(df["lng"].mean())},
        "wilayah": daftar_wilayah(df),
        "kafe": daftar_kafe(df),
        "scraper": SCRAPER_AKTIF,
        "admin": ADMIN_AKTIF,
    }


def berkas_menu(id_: str) -> list[str]:
    """Foto menu kafe ini di data/menu (menu-<id>-NN.jpg dari scraping/Admin; admin-<id>-N.jpg berkas lama)."""
    if not FOLDER_MENU.is_dir():
        return []
    awal = nama_aman(id_)
    return sorted(p.name for p in FOLDER_MENU.glob(f"menu-{awal}-*.jpg")) or sorted(
        p.name for p in FOLDER_MENU.glob(f"admin-{awal}-*.jpg"))


def nama_aman(id_: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in id_)


def daftar_admin(kabupaten="", kecamatan="", cari="", status="kosong", offset=0, limit=30) -> dict:
    """Daftar kafe di data induk untuk diisi harganya. status: kosong (belum ada harga), terisi, manual, semua."""
    _, df = data_bawaan(mentah=True)
    if df is None:
        raise GalatLayanan(404, "Belum ada data induk.")
    total_kosong = int(df["harga_kopi"].isna().sum())
    d = df
    if kabupaten:
        d = d[d["kabupaten"] == kabupaten]
    if kecamatan:
        d = d[d["kecamatan"] == kecamatan]
    if cari.strip():
        q = cari.strip().lower()
        d = d[d["nama_maps"].astype(str).str.lower().str.contains(q, regex=False) | d["alamat"].str.lower().str.contains(q, regex=False)]
    ada_harga = d["harga_americano"].notna() | d["harga_latte"].notna()
    if status == "kosong":
        d = d[~ada_harga]
    elif status == "terisi":
        d = d[ada_harga]
    elif status == "manual":
        d = d[d["harga_manual"]]
    elif status == "koreksi":
        d = d[d["dikoreksi"]]
    elif status == "tersembunyi":
        d = d[d["disembunyikan"]]
    d = d.sort_values(["kabupaten", "kecamatan", "nama_maps"])
    nilai = lambda v: None if pd.isna(v) else float(v)  # noqa: E731
    return {
        "total_data": int(len(df)),
        "total_kosong": total_kosong,
        "jumlah": int(len(d)),
        "kafe": [
            {
                "id": r.id, "nama": r.nama_maps, "kabupaten": r.kabupaten, "kecamatan": r.kecamatan, "alamat": r.alamat,
                "harga_americano": nilai(r.harga_americano), "harga_latte": nilai(r.harga_latte), "manual": bool(r.harga_manual),
                "maps": r.link_tempat or r.link_maps, "foto": url_foto(getattr(r, "foto", None), {}),
                "menu": [f"/menu/{n}" for n in berkas_menu(r.id)],
                "kategori": str(r.kategori) if pd.notna(r.kategori) else "", "rating": nilai(r.rating),
                "lat": float(r.lat), "lng": float(r.lng), "buka_24_jam": str(r.buka_24_jam),
                "dikoreksi": bool(r.dikoreksi), "disembunyikan": bool(r.disembunyikan),
            }
            for r in d.iloc[offset:offset + limit].itertuples()
        ],
    }


def simpan_harga_admin(id_: str, americano, latte) -> dict:
    _, df = data_bawaan(mentah=True)
    baris = df[df["id"] == id_] if df is not None else None
    if baris is None or not len(baris):
        raise GalatLayanan(404, "Kafe tidak ditemukan di data induk.")
    for nama, v in (("Americano", americano), ("Latte", latte)):
        if v is not None and not 1000 <= v <= 500_000:
            raise GalatLayanan(422, f"Harga {nama} harus antara Rp 1.000 dan Rp 500.000.")
    r = baris.iloc[0]
    simpan_harga_manual({"id": id_, "nama_maps": r.nama_maps, "kabupaten": r.kabupaten, "kecamatan": r.kecamatan,
                         "harga_americano": americano, "harga_latte": latte})
    muat_ulang()
    return {"id": id_, "harga_americano": americano, "harga_latte": latte}


def tautan_kafe(id_: str) -> tuple[str, str]:
    """(nama, tautan Maps) untuk membuka tab Menu kafe itu."""
    _, df = data_bawaan(mentah=True)
    baris = df[df["id"] == id_] if df is not None else None
    if baris is None or not len(baris):
        raise GalatLayanan(404, "Kafe tidak ditemukan di data induk.")
    r = baris.iloc[0]
    return r.nama_maps, r.link_tempat or r.link_maps


def periksa_masukan(lat, lng, maks_km, limit, min_ulasan=0):
    """Batas yang sama untuk FastAPI dan Flask."""
    if not -90 <= lat <= 90:
        raise GalatLayanan(422, "Input tidak valid: lat harus antara -90 dan 90.")
    if not -180 <= lng <= 180:
        raise GalatLayanan(422, "Input tidak valid: lng harus antara -180 dan 180.")
    if not 0 < maks_km <= 500:
        raise GalatLayanan(422, "Input tidak valid: maks_km harus lebih dari 0 dan paling besar 500.")
    if not 1 <= limit <= MAKS_HASIL:
        raise GalatLayanan(422, f"Input tidak valid: limit harus 1 sampai {MAKS_HASIL}.")
    if not 0 <= min_ulasan <= 1_000_000:
        raise GalatLayanan(422, "Input tidak valid: min_ulasan harus 0 sampai 1000000.")


def simulasi(jarak_km, rating, harga, rata, hemat=True) -> dict:
    """Penjelasan tahap demi tahap untuk satu masukan: kafe yang dipilih, atau angka yang digeser pengguna."""
    for nama, v, bawah, atas in (
        ("jarak_km", jarak_km, 0, 500), ("rating", rating, 1, 5), ("harga", harga, 1000, 500_000),
        ("rata", rata, 1000, 500_000),
    ):
        if not bawah <= v <= atas:
            raise GalatLayanan(422, f"Input tidak valid: {nama} harus antara {bawah} dan {atas}.")
    return jelaskan(jarak_km, rating, harga, rata, hemat)


def _kafe_ringkas(r, unggahan, lat, lng):
    return {
        "id": r.id,
        "nama": r.nama_maps,
        "jenis": r.jenis,
        "kabupaten": r.kabupaten,
        "kecamatan": r.kecamatan,
        "alamat": r.alamat,
        "harga": r.harga_label,
        "harga_americano": None if pd.isna(r.harga_kopi) else float(r.harga_kopi),
        "harga_sumber": r.harga_sumber if isinstance(r.harga_sumber, str) else None,
        "rating": float(r.rating),
        "jumlah_ulasan": _bulat(getattr(r, "jumlah_ulasan", None)),
        "buka_24_jam": r.buka_24_jam == "Ya",
        "jarak_km": float(r.jarak_km),
        "lat": float(r.lat),
        "lng": float(r.lng),
        "foto": url_foto(getattr(r, "foto", None), unggahan),
        "maps": r.link_maps,
        "rute": link_rute(lat, lng, r.kueri_maps),
    }


def hitung_rekomendasi(lat, lng, hemat=True, maks_km=10, kecamatan=(), jenis=(), hanya_24=False, limit=10,
                       berkas=None, foto=(), kabupaten=(), pilihan=(), min_ulasan=0) -> dict:
    """Hitung skor fuzzy Tsukamoto tiap kafe dari lokasi pengguna, lalu kembalikan yang terbaik.

    `pilihan` = id kafe yang dipilih sendiri (mode 'Bandingkan pilihan saya'); filter lain tetap berlaku.
    Rata-rata harga Americano (dasar himpunan murah/mahal) dihitung dari kafe di wilayah yang dipilih.
    """
    periksa_masukan(lat, lng, maks_km, limit, min_ulasan)
    sumber, df = ambil_data(berkas)
    unggahan = foto_unggahan(list(foto))
    kabupaten, kecamatan, pilihan = list(kabupaten), list(kecamatan), list(pilihan)
    wilayah = saring_wilayah(df, kabupaten, kecamatan)
    rata = rata_harga(wilayah)
    df = hitung(df, lat, lng, hemat, rata)
    syarat = (maks_km, kecamatan, list(jenis), hanya_24, kabupaten, pilihan, min_ulasan)
    terpilih = saring(df, *syarat)
    dinilai = terpilih[terpilih["skor"].notna()]
    tanpa_harga = terpilih[terpilih["skor"].isna()]

    hasil = []
    for urut, r in enumerate(dinilai.head(MAKS_HASIL if pilihan else limit).itertuples(), start=1):
        hasil.append({
            "peringkat": urut,
            **_kafe_ringkas(r, unggahan, lat, lng),
            "skor": float(r.skor),
            "perhitungan": rincian(r, hemat, rata),
        })
    return {
        "sumber": sumber,
        "mode": "Hemat" if hemat else "Bebas",
        "total_data": int(len(df)),
        "jumlah_wilayah": int(len(wilayah)),
        "jumlah": int(len(dinilai)),
        "jumlah_tanpa_harga": int(len(tanpa_harga)),
        "harga_rata_rata": rata,
        "harga_rata_label": label_rupiah(rata) if rata else None,
        "kendala": ringkasan_kendala(df, syarat_tegas(*syarat)),
        "kecamatan_tersedia": sorted(df["kecamatan"].unique().tolist()),
        "wilayah_tersedia": daftar_wilayah(df),
        "hasil": hasil,
        "tanpa_harga": [_kafe_ringkas(r, unggahan, lat, lng) for r in tanpa_harga.head(MAKS_TANPA_HARGA).itertuples()],
        "peta": [
            {"nama": r.nama_maps, "lat": float(r.lat), "lng": float(r.lng)}
            for r in terpilih.head(300).itertuples()
        ],
    }
