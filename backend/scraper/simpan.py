"""Menyimpan dan memuat hasil pencarian.

Satu pencarian = satu folder di data/hasil/<nama>/ yang langsung bisa dipakai SPK:
    <nama>.xlsx   sheet Data (format SPK)
    foto/         foto kafe, nama filenya ada di kolom `foto`
    menu/         foto menu sumber harga Americano/Latte (untuk dicek manual)
    data.json     data lengkap tanpa foto, supaya pembacaan harga bisa dilanjutkan di hari lain
Pakai di SPK:  DATA_DIR=data/hasil/<nama>  (lihat README).
"""
import json
from pathlib import Path

from .excel import tulis_excel
from .parse import HARI, KATA_KUNCI, kunci_tema
from .pengaturan import HASIL, foto_nama, nama_foto_menu, simpan_foto_menu

_POLOS = [
    "nama_maps", "kategori", "alamat", "kecamatan", "kabupaten", "sesuai_wilayah", "jarak_km", "lat", "lng", "telepon",
    "website", "link_maps", "harga_min", "harga_max", "rating", "jumlah_ulasan", "bisa_di_tempat", "layanan",
    "buka_24_jam", "wilayah_dicari", "tanggal_ambil",
]
ITEM_MENU = ("americano", "latte")


def ke_baris(item: dict) -> dict:
    """Item hasil scraping -> baris Excel {nama_kolom: nilai}."""
    b = {k: item.get(k) for k in _POLOS}
    b["foto"] = foto_nama(item["nama_maps"], item["link_maps"]) if item.get("_foto") else None
    ada_harga = False
    for nama in ITEM_MENU:
        if item.get(f"harga_{nama}"):
            ada_harga = True
            b[f"harga_{nama}"] = item[f"harga_{nama}"]
            b[f"varian_{nama}"] = item.get(f"varian_{nama}")
            if item.get(f"_sumber_{nama}"):  # nomor foto menu kopi yang disimpan, tempat harga terbaca
                b[f"sumber_{nama}"] = nama_foto_menu(item["link_maps"], item[f"_sumber_{nama}"])
    # Foto menu yang disimpan (halaman kopi saja bila sudah dibaca), sama dengan nama berkas di data/menu.
    menu = [nama_foto_menu(item["link_maps"], i) for i in range(1, len(item.get("_menu_foto") or []) + 1)]
    b["foto_menu"] = ", ".join(menu) or None
    if ada_harga:
        b["termasuk_pajak"] = item.get("termasuk_pajak")
        b["model_harga"] = item.get("model_harga")
    for h in HARI:
        jam = (item.get("_jam") or {}).get(h) or {}
        b[f"{h.lower()}_buka"] = jam.get("buka")
        b[f"{h.lower()}_tutup"] = jam.get("tutup")
    via = item.get("_via") or []
    for kata in KATA_KUNCI:
        b[kunci_tema(kata)] = "Ya" if kata in via else "Tidak"
    b["ditemukan_via"] = ", ".join(via)
    return b


def simpan_hasil(items: list[dict], nama: str, meta: dict) -> Path | None:
    """Tulis folder hasil. Mengembalikan path file Excel (None bila tidak ada hasil)."""
    if not items:
        return None
    folder = HASIL / nama
    (folder / "foto").mkdir(parents=True, exist_ok=True)
    for it in items:
        if it.get("_foto"):  # foto utama kafe
            (folder / "foto" / foto_nama(it["nama_maps"], it["link_maps"])).write_bytes(it["_foto"])
        if "_menu_foto" in it:  # hanya halaman menu kopi (lihat peramban.terapkan_harga), di data/menu
            simpan_foto_menu(it["link_maps"], it["_menu_foto"])
    berkas = folder / f"{nama}.xlsx"
    tulis_excel(berkas, [ke_baris(it) for it in items])
    tanpa_foto = [{k: v for k, v in it.items() if not isinstance(v, bytes) and k != "_menu_foto"} for it in items]
    (folder / "data.json").write_text(json.dumps({"meta": meta, "items": tanpa_foto}, ensure_ascii=False), encoding="utf-8")
    return berkas


def muat_hasil(nama: str):
    """Muat data.json sebuah hasil, lengkap dengan foto yang dibaca ulang dari disk. -> (meta, items)."""
    folder = HASIL / nama.removesuffix(".xlsx")
    berkas = folder / "data.json"
    if not berkas.is_file():
        raise FileNotFoundError(f"Tidak ada {berkas}. Cari dulu dengan: python -m scraper cari ...")
    isi = json.loads(berkas.read_text(encoding="utf-8"))

    def baca(sub, n):
        p = folder / sub / n
        return p.read_bytes() if p.is_file() else None

    for it in isi["items"]:
        it["_foto"] = baca("foto", foto_nama(it["nama_maps"], it["link_maps"]))
    return isi["meta"], isi["items"]
