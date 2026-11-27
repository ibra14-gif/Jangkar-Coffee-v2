"""Pekerjaan tingkat atas, dipakai bersama oleh CLI (`python -m scraper`) dan menu Scraping di web (api.py).

Setiap pekerjaan memperbarui data induk (data/kafe.xlsx) di akhir, jadi hasilnya langsung terpakai di menu Fuzzy.
"""
from .pengaturan import INDUK


def cari(desa="", kecamatan="", kabupaten="", lokasi=None, radius_km=3.0, maks=None, saring=True, ambil_menu=True,
         baca_harga="ocr", lapor=print) -> dict:
    """Cari kafe lewat Google Maps, simpan ke data/hasil/<nama>/, lalu gabungkan ke data induk."""
    from .gabung import gabung
    from .parse import nama_hasil
    from .peramban import cari as cari_maps
    from .simpan import simpan_hasil

    if not lokasi and not (kecamatan or kabupaten):
        raise ValueError("Isi kecamatan atau kabupaten (desa opsional), atau ambil lokasi.")
    radius = radius_km if lokasi else None
    nama = nama_hasil(desa, kecamatan, kabupaten, lokasi, radius)
    meta = {"desa": desa, "kecamatan": kecamatan, "kabupaten": kabupaten, "lokasi": lokasi, "radius_km": radius}

    def simpan_sementara(rows):
        simpan_hasil(rows, nama, meta)
        gabung()
        lapor(f"Tersimpan dan masuk data induk ({len(rows)} kafe). Harga menu menyusul...")

    hasil = cari_maps(desa, kecamatan, kabupaten, lokasi, radius, maks, saring, ambil_menu, baca_harga, lapor=lapor,
                      simpan_sementara=simpan_sementara)
    meta["tanggal"] = hasil["tanggal"]
    berkas = simpan_hasil(hasil["rows"], nama, meta)
    total = gabung()[1] if berkas else None
    pesan = f"Selesai: {len(hasil['rows'])} kafe diterima, {hasil['dibuang']} dibuang di luar wilayah/jangkauan."
    if total is not None:
        pesan += f" Data induk sekarang {total} kafe."
    if not hasil["login"]:
        pesan += " Catatan: belum login Google, harga dan makan di tempat kemungkinan kosong (python -m scraper login)."
    if hasil["kuota_habis"]:
        pesan += " Kuota Gemini habis; lanjutkan harga menu nanti (atau pakai OCR)."
    lapor(pesan)
    return {"nama": nama, "diterima": len(hasil["rows"]), "dibuang": hasil["dibuang"], "total_induk": total,
            "login": hasil["login"], "kuota_habis": hasil["kuota_habis"], "pesan": pesan}


def isi_harga(nama=None, maks=None, lapor=print, baca_harga="ocr") -> dict:
    """Lanjutkan pembacaan harga menu: untuk satu hasil pencarian (`nama`), atau untuk data induk (nama=None)."""
    from .gabung import gabung, isi_harga_induk
    from .peramban import isi_harga_kosong
    from .simpan import muat_hasil, simpan_hasil

    if nama:
        from .pengaturan import foto_menu_tersimpan

        meta, items = muat_hasil(nama)
        r = isi_harga_kosong(items, maks, lapor, baca_harga, foto_tersimpan=lambda x: foto_menu_tersimpan(x.get("link_maps")))
        simpan_hasil(items, nama.removesuffix(".xlsx"), meta)
        gabung()
    else:
        r = isi_harga_induk(maks, lapor=lapor, baca_harga=baca_harga)
    r["pesan"] = (f"Selesai: {r['dibuka']} kafe dibuka dari {r['target']} yang belum terbaca, {r['terisi']} terisi harga,"
                  f" {r['tersisa']} masih belum terbaca.")
    if r["kuota_habis"]:
        r["pesan"] += " Kuota Gemini habis; ulangi setelah reset (±15.00 WIB) atau ganti GEMINI_MODEL."
    lapor(r["pesan"])
    return r


def gabung(dari=(), lapor=print) -> dict:
    from .gabung import NAMA_RINGKASAN, gabung as gabung_semua
    from .pengaturan import HASIL

    daftar, unik, dibaca, n = gabung_semua(dari)
    lapor(f"Selesai: {unik} kafe unik dari {n} berkas ({dibaca - unik} duplikat digabung) -> {INDUK}")
    for g in daftar:
        lapor(f"  {g['nama']}: {len(g['rows'])}")
    lapor(f"Ringkasan per kabupaten: {HASIL / NAMA_RINGKASAN}")
    return {"total": unik, "wilayah": [{"nama": g["nama"], "jumlah": len(g["rows"])} for g in daftar]}
