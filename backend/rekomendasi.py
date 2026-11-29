"""Alur data → rekomendasi, tanpa kode UI. Dipakai bersama oleh API FastAPI/Flask (dan Streamlit lama).

Harga yang dinilai fuzzy = harga Americano pas dari foto menu. Kafe tanpa Americano tetapi punya Café Latte
diberi Americano dari kafe lain yang harga Latte-nya sama (atau paling dekat). Kafe tanpa keduanya tetap
ditampilkan tetapi tidak dirangking. Himpunan murah/mahal relatif terhadap rata-rata harga Americano
di wilayah yang dipilih (lihat fuzzy_core.keanggotaan_harga_pas).
"""
import hashlib
import re
from urllib.parse import quote_plus

import pandas as pd

from fuzzy_core import (
    RULES, batas_harga, fuzzifikasi, harga_cocok, haversine, keanggotaan_harga_pas, label_rupiah, tsukamoto_tempat,
)

WAJIB = ["nama_maps", "rating", "lat", "lng"]
JENIS_UTAMA = ["Kedai Kopi", "Kafe"]
TIDAK_DIKETAHUI = "Tidak diketahui"


class DataTidakValid(ValueError):
    """Berkas Excel tidak bisa dipakai (kolom kurang, sheet tidak ada, dsb.)."""


def _id_kafe(link, nama, alamat):
    """Id tetap per kafe: kode tempat Google dari tautan Maps, atau hash nama + alamat."""
    m = re.search(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)", str(link or ""), re.I)
    if m:
        return m.group(1)
    return hashlib.sha1(f"{nama}|{alamat}".lower().encode()).hexdigest()[:16]


def isi_harga_americano(americano: pd.Series, latte: pd.Series):
    """(harga, sumber) per kafe. Americano apa adanya; bila kosong tetapi Latte ada, ambil median Americano dari kafe
    dengan harga Latte yang sama, atau dari kafe dengan harga Latte paling dekat. Sumber: 'americano', 'latte', None."""
    acuan = pd.DataFrame({"a": americano, "l": latte}).dropna()
    harga, sumber = [], []
    for a, lt in zip(americano, latte):
        if pd.notna(a):
            harga.append(float(a))
            sumber.append("americano")
        elif pd.notna(lt) and len(acuan):
            selisih = (acuan["l"] - lt).abs()
            harga.append(float(acuan.loc[selisih == selisih.min(), "a"].median()))
            sumber.append("latte")
        else:
            harga.append(float("nan"))
            sumber.append(None)
    return harga, sumber


def _kolom_angka(df, nama):
    return pd.to_numeric(df[nama], errors="coerce") if nama in df else pd.Series(float("nan"), index=df.index)


KOREKSI_TEKS = ("nama_maps", "kategori", "kabupaten", "kecamatan", "alamat", "buka_24_jam")
KOREKSI_ANGKA = ("rating", "lat", "lng")
KOLOM_KOREKSI = KOREKSI_TEKS + KOREKSI_ANGKA + ("sembunyikan",)


def terapkan_koreksi(df: pd.DataFrame, koreksi: dict) -> pd.DataFrame:
    """`koreksi` = {id: {kolom: nilai}}; nilai kosong = pakai data scraping. Menambah kolom `dikoreksi`, `disembunyikan`."""
    df = df.copy()
    df["dikoreksi"] = False
    df["disembunyikan"] = False
    if not koreksi:
        return df
    for kolom in KOREKSI_TEKS + KOREKSI_ANGKA:
        if kolom in df:
            df[kolom] = df[kolom].astype(object)
    for i, id_ in enumerate(df["id"]):
        k = koreksi.get(id_)
        if not k:
            continue
        for kolom in KOREKSI_TEKS + KOREKSI_ANGKA:
            v = k.get(kolom)
            if v is None or str(v).strip() == "":
                continue
            df.at[i, kolom] = float(v) if kolom in KOREKSI_ANGKA else str(v).strip()
            df.at[i, "dikoreksi"] = True
        if str(k.get("sembunyikan") or "").strip().lower() in ("1", "ya", "true"):
            df.at[i, "disembunyikan"] = True
            df.at[i, "dikoreksi"] = True
    for kolom in KOREKSI_ANGKA:
        df[kolom] = pd.to_numeric(df[kolom], errors="coerce")
    return df


def muat_data(sumber, harga_manual=None, sheet="Data", koreksi=None, sertakan_tersembunyi=False) -> pd.DataFrame:
    """Baca sheet `Data` (atau `sheet` lain, mis. "Data Mentah" untuk Admin), lengkapi kolom turunan (id, jenis, wilayah, tautan Maps, harga Americano).

    `harga_manual` = {id: {"harga_americano": x|None, "harga_latte": y|None}} dari menu Admin. Nilainya menggantikan
    harga di Excel (termasuk hasil Gemini) untuk kafe itu, karena admin membacanya langsung dari foto menu.
    `koreksi` = {id: {kolom: nilai}} dari menu Admin untuk memperbaiki hasil scraping (lihat terapkan_koreksi).
    Kafe yang disembunyikan admin tidak ikut kecuali `sertakan_tersembunyi=True` (daftar Admin).
    """
    try:
        df = pd.read_excel(sumber, sheet_name=sheet)
    except ValueError as e:  # sheet tidak ada
        raise DataTidakValid(f"Sheet '{sheet}' tidak ditemukan di file Excel.") from e
    kurang = [k for k in WAJIB if k not in df.columns]
    if kurang:
        raise DataTidakValid("Kolom wajib tidak ada di file: " + ", ".join(kurang))
    df = df.dropna(subset=WAJIB).reset_index(drop=True)

    if "buka_24_jam" not in df:
        df["buka_24_jam"] = TIDAK_DIKETAHUI
    if "kategori" not in df:
        df["kategori"] = "Lainnya"
    df["alamat"] = df["alamat"].fillna("").astype(str) if "alamat" in df else ""
    link_asli = df["link_maps"] if "link_maps" in df else pd.Series("", index=df.index)
    df["id"] = [_id_kafe(lk, n, a) for lk, n, a in zip(link_asli, df["nama_maps"], df["alamat"])]
    df = df.drop_duplicates("id").reset_index(drop=True)
    # Koreksi admin (data scraping yang kurang lengkap/salah) diterapkan setelah id tetap terbentuk.
    df = terapkan_koreksi(df, koreksi or {})
    if not sertakan_tersembunyi:
        df = df[~df["disembunyikan"]].reset_index(drop=True)
    for kolom in ("kecamatan", "kabupaten"):
        nilai = df[kolom] if kolom in df else pd.Series(None, index=df.index, dtype=object)
        df[kolom] = nilai.fillna(TIDAK_DIKETAHUI).astype(str).str.strip().replace("", TIDAK_DIKETAHUI)
    df["jenis"] = df["kategori"].where(df["kategori"].isin(JENIS_UTAMA), "Lainnya")
    df["jumlah_ulasan"] = _kolom_angka(df, "jumlah_ulasan")
    # Tautan tempat asli dari scraper (bila ada), untuk membuka tab Menu kafe itu di menu Admin.
    df["link_tempat"] = [str(lk) if str(lk).startswith("http") else "" for lk in df.get("link_maps", pd.Series("", index=df.index))]
    for kolom in ("harga_americano", "harga_latte"):
        df[kolom] = _kolom_angka(df, kolom)
    df["harga_manual"] = False
    for i, id_ in enumerate(df["id"]):
        manual = (harga_manual or {}).get(id_)
        if manual is not None:
            df.loc[i, "harga_americano"] = manual.get("harga_americano")
            df.loc[i, "harga_latte"] = manual.get("harga_latte")
            df.loc[i, "harga_manual"] = True
    # Kolom link_maps di Excel hanya berisi teks "Buka di Maps". Tautan dibentuk dari nama + alamat
    # supaya Google Maps langsung membuka kafenya, bukan sekadar titik koordinat.
    kueri = (df["nama_maps"].astype(str) + " " + df["alamat"].astype(str)).str.strip()
    df["kueri_maps"] = kueri.map(quote_plus)
    df["link_maps"] = "https://www.google.com/maps/search/?api=1&query=" + df["kueri_maps"]

    df["harga_latte_angka"] = _kolom_angka(df, "harga_latte")
    harga, sumber_harga = isi_harga_americano(_kolom_angka(df, "harga_americano"), df["harga_latte_angka"])
    df["harga_kopi"] = pd.Series(harga, index=df.index, dtype=float)
    df["harga_sumber"] = sumber_harga
    df["harga_label"] = [
        "Harga belum ada" if pd.isna(h) else label_rupiah(h) + (" (dari Latte)" if s == "latte" else "")
        for h, s in zip(df["harga_kopi"], df["harga_sumber"])
    ]
    return df


def saring_wilayah(df: pd.DataFrame, kabupaten=(), kecamatan=()) -> pd.DataFrame:
    if kabupaten:
        df = df[df["kabupaten"].isin(kabupaten)]
    if kecamatan:
        df = df[df["kecamatan"].isin(kecamatan)]
    return df


def rata_harga(df: pd.DataFrame):
    """Rata-rata harga Americano (termasuk yang diisi dari Latte); None bila tidak ada harga sama sekali."""
    h = df["harga_kopi"].dropna()
    return float(h.mean()) if len(h) else None


def hitung(df: pd.DataFrame, lat: float, lng: float, hemat: bool, rata) -> pd.DataFrame:
    """Tambah kolom jarak_km, keanggotaan harga, dan skor (z akhir Tsukamoto, 0–100). Kafe tanpa harga: skor kosong."""
    df = df.copy()
    df["jarak_km"] = [haversine(lat, lng, a, b) for a, b in zip(df["lat"], df["lng"])]
    mu = [keanggotaan_harga_pas(h, rata) if rata and pd.notna(h) else (None, None) for h in df["harga_kopi"]]
    for i, nama in enumerate(("mu_murah", "mu_mahal")):
        df[nama] = [m[i] for m in mu]
    df["skor"] = pd.to_numeric([
        tsukamoto_tempat(r.jarak_km, r.rating, r.mu_mahal, hemat)[0]
        if r.mu_mahal is not None and pd.notna(r.mu_mahal) else None
        for r in df.itertuples()
    ], errors="coerce")
    return df


WILAYAH = ("kabupaten", "kecamatan")


def syarat_tegas(maks_km=None, kecamatan=(), jenis=(), hanya_24=False, kabupaten=(), pilihan=(), min_ulasan=0) -> list:
    """Hard constraint, urut sesuai penerapannya. `lolos` = None bila syarat itu tidak diatur pengguna."""
    km = "" if maks_km is None else f"{maks_km:g}".replace(".", ",")
    daftar = (
        ("kabupaten", "Kabupaten / kota", ", ".join(kabupaten), "di luar kabupaten/kota terpilih",
         (lambda d: d["kabupaten"].isin(kabupaten)) if kabupaten else None),
        ("kecamatan", "Kecamatan", ", ".join(kecamatan), "di luar kecamatan terpilih",
         (lambda d: d["kecamatan"].isin(kecamatan)) if kecamatan else None),
        ("jarak", "Jarak maksimum", f"≤ {km} km", f"lebih dari {km} km",
         (lambda d: d["jarak_km"] <= maks_km) if maks_km is not None else None),
        ("jenis", "Jenis kafe", ", ".join(jenis), "jenisnya tidak dipilih",
         (lambda d: d["jenis"].isin(jenis)) if jenis else None),
        ("buka_24", "Buka 24 jam", "wajib", "tidak tercatat buka 24 jam",
         (lambda d: d["buka_24_jam"] == "Ya") if hanya_24 else None),
        ("ulasan", "Jumlah ulasan", f"≥ {min_ulasan}", f"ulasannya kurang dari {min_ulasan} atau tidak tercatat",
         (lambda d: d["jumlah_ulasan"] >= min_ulasan) if min_ulasan else None),
        ("pilihan", "Pilih sendiri", f"{len(pilihan)} kafe dicentang", "tidak dicentang",
         (lambda d: d["id"].isin(pilihan)) if pilihan else None),
    )
    return [
        {"kunci": kunci, "nama": nama, "nilai": nilai if lolos else "tidak diatur", "alasan": alasan, "lolos": lolos}
        for kunci, nama, nilai, alasan, lolos in daftar
    ]


def saring(df: pd.DataFrame, maks_km=None, kecamatan=(), jenis=(), hanya_24=False, kabupaten=(), pilihan=(),
           min_ulasan=0) -> pd.DataFrame:
    """Filter tegas (crisp), lalu urutkan dari skor tertinggi (kafe tanpa skor di belakang)."""
    for s in syarat_tegas(maks_km, kecamatan, jenis, hanya_24, kabupaten, pilihan, min_ulasan):
        if s["lolos"]:
            df = df[s["lolos"](df)]
    return df.sort_values(["skor", "jarak_km"], ascending=[False, True], na_position="last")


def ringkasan_kendala(df: pd.DataFrame, syarat: list, contoh=3) -> dict:
    """Berapa kafe gugur di tiap hard constraint, dan contoh kafe berskor tinggi yang gugur.

    `df` = hasil `hitung` (semua kafe, sudah berskor). Contoh diambil dari wilayah terpilih saja, karena skor
    dihitung memakai rata-rata harga wilayah itu.
    """
    sisa, langkah = df, []
    for s in syarat:
        sebelum = len(sisa)
        if s["lolos"]:
            sisa = sisa[s["lolos"](sisa)]
        langkah.append({"kunci": s["kunci"], "nama": s["nama"], "nilai": s["nilai"], "aktif": s["lolos"] is not None,
                        "gugur": sebelum - len(sisa), "tersisa": len(sisa)})
    # Syarat terakhir: tanpa data harga, skor tidak bisa dihitung.
    berskor = int(sisa["skor"].notna().sum())
    langkah.append({"kunci": "harga", "nama": "Punya data harga", "nilai": "wajib", "aktif": True,
                    "gugur": len(sisa) - berskor, "tersisa": berskor})

    kandidat = df[df["skor"].notna()]
    for s in syarat:
        if s["lolos"] and s["kunci"] in WILAYAH:
            kandidat = kandidat[s["lolos"](kandidat)]
    lain = [s for s in syarat if s["lolos"] and s["kunci"] not in WILAYAH]
    gagal = [(s["alasan"], ~s["lolos"](kandidat)) for s in lain]
    tersingkir = []
    for i, r in kandidat.sort_values(["skor", "jarak_km"], ascending=[False, True]).iterrows():
        alasan = [teks for teks, mask in gagal if mask[i]]
        if alasan:
            tersingkir.append({"nama": r["nama_maps"], "skor": float(r["skor"]), "jarak_km": float(r["jarak_km"]),
                               "alasan": alasan})
        if len(tersingkir) == contoh:
            break
    return {"total": len(df), "langkah": langkah, "tersingkir": tersingkir}


def link_rute(lat: float, lng: float, kueri_maps: str) -> str:
    return f"https://www.google.com/maps/dir/?api=1&origin={lat},{lng}&destination={kueri_maps}&travelmode=driving"


def rincian(baris, hemat: bool, rata) -> dict:
    """Langkah-langkah perhitungan fuzzy satu kafe: harga masukan, fuzzifikasi, tiap aturan, z akhir."""
    z, zs = tsukamoto_tempat(baris.jarak_km, baris.rating, baris.mu_mahal, hemat)
    murah_penuh, mahal_penuh = batas_harga(rata)
    return {
        "harga": {
            "americano": float(baris.harga_kopi),
            "sumber": baris.harga_sumber,
            "latte": None if pd.isna(baris.harga_latte_angka) else float(baris.harga_latte_angka),
            "rata_rata": rata,
            "murah_penuh": murah_penuh,
            "mahal_penuh": mahal_penuh,
        },
        "fuzzifikasi": {
            **fuzzifikasi(baris.jarak_km, baris.rating),
            "murah": float(baris.mu_murah),
            "mahal": float(baris.mu_mahal),
            "cocok": float(harga_cocok(baris.mu_mahal, hemat)),
        },
        "aturan": [
            {"aturan": nama, "alpha": a, "z": zi, "alpha_z": a * zi} for nama, (a, zi) in zip(RULES, zs)
        ],
        "z_akhir": z,
    }
