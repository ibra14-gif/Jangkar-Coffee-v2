"""Menulis Excel hasil scraping dalam format yang dibaca SPK (sheet `Data`, lihat rekomendasi.muat_data).

Tidak ada perhitungan atau skor di sini: semua kolom adalah data apa adanya dari Maps atau dari foto menu,
dikelompokkan dan diberi warna header per kelompok, dengan catatan penjelasan di header.
Baris = dict {nama_kolom: nilai}; None = sel kosong.
"""
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .parse import HARI, KATA_KUNCI, kunci_tema

WARNA = {
    "utama": "B91C1C",
    "identitas": "0F766E", "harga": "B45309", "reputasi": "1D4ED8", "layanan": "6D28D9", "tema": "9D174D", "meta": "475569",
}


def _k(grup, nama, lebar, catatan=None):
    return {"grup": grup, "nama": nama, "lebar": lebar, "catatan": catatan}


KOLOM = [
    _k("identitas", "nama_maps", 38),
    _k("utama", "foto", 30, "Foto utama kafe (500x700) di folder foto/ di sebelah file Excel ini. Klik untuk membuka. SPK menampilkannya di kartu."),
    _k("utama", "foto_menu", 44, "Satu lembar foto menu yang memuat Americano dan Café Latte (folder menu/). Klik untuk membuka. "
       "Bila keduanya tidak ada di satu lembar, dua lembar dipisah koma."),
    _k("utama", "harga_americano", 16, "Rupiah. Harga Americano polos dari lembar menu di foto_menu, versi TERMURAH (Regular). "
       "Bila menu tidak punya Americano, dipakai Black/Kopi Hitam. Sumber: model_harga."),
    _k("utama", "harga_latte", 13, "Rupiah. Harga Café Latte polos dari lembar menu yang sama, versi TERMURAH. "
       "Bila menu tidak punya Latte, dipakai White."),
    _k("utama", "kelengkapan", 30, "Lengkap = ada foto kafe, foto menu, harga Americano, dan harga Latte. Selain itu: yang masih kurang."),
    _k("identitas", "kategori", 22, "Kategori utama menurut Maps. SPK: 'Kedai Kopi' dan 'Kafe' jadi jenis sendiri, sisanya 'Lainnya'."),
    _k("identitas", "alamat", 56),
    _k("identitas", "kecamatan", 20, "Dibaca dari alamat Maps, bukan dari input."),
    _k("identitas", "kabupaten", 22),
    _k("identitas", "sesuai_wilayah", 15, "Ya/Tidak/Tidak diketahui: apakah alamat cocok dengan kecamatan dan kabupaten yang dicari."),
    _k("identitas", "jarak_km", 11, "Jarak garis lurus dari lokasi pencari (km). Hanya ada bila pencarian memakai lokasi. SPK menghitung ulang jarak dari lokasi pengguna."),
    _k("identitas", "lat", 12),
    _k("identitas", "lng", 12),
    _k("identitas", "telepon", 18),
    _k("identitas", "website", 28),
    _k("identitas", "link_maps", 16),
    _k("harga", "harga_min", 11, "Rupiah. Perkiraan pengeluaran per orang menurut Maps. Kategori termurah 'Rp 1–25.000' disimpan 0–25.000."),
    _k("harga", "harga_max", 11, "Rupiah. Batas atas rentang harga per orang menurut Maps."),
    _k("harga", "varian_americano", 16, "panas, dingin, reguler (tidak dibedakan), atau tidak_jelas."),
    _k("harga", "varian_latte", 14, "panas, dingin, reguler (tidak dibedakan), atau tidak_jelas."),
    _k("harga", "termasuk_pajak", 17, "ya / tidak / tidak_diketahui menurut foto menu."),
    _k("harga", "sumber_americano", 34, "Nama file foto menu tempat harga Americano dibaca (folder menu/)."),
    _k("harga", "sumber_latte", 34, "Nama file foto menu tempat harga Café Latte dibaca (folder menu/)."),
    _k("harga", "model_harga", 22, "Model Gemini yang membaca harga. Model 'lite' lebih sering salah baca: cek fotonya."),
    _k("reputasi", "rating", 8, "Bintang Maps, 1-5."),
    _k("reputasi", "jumlah_ulasan", 14),
    _k("layanan", "bisa_di_tempat", 15, "Ya/Tidak/Tidak diketahui: melayani makan di tempat. Terisi bila profil Chrome login Google."),
    _k("layanan", "layanan", 44, "Label layanan apa adanya dari Maps."),
    _k("layanan", "buka_24_jam", 13, "Ya/Tidak. SPK memakainya untuk filter 'hanya 24 jam'."),
    *[
        k
        for h in HARI
        for k in (
            _k("layanan", f"{h.lower()}_buka", 12,
               "Jam sebagai waktu Excel. Tutup lewat tengah malam tampil di atas 24:00 (26:00 = 02.00)." if h == "Senin" else None),
            _k("layanan", f"{h.lower()}_tutup", 12),
        )
    ],
    *[
        _k("tema", kunci_tema(kata), 14,
           f'Ya = kafe ini muncul di pencarian Maps "{kata}". Hanya indikasi dari hasil Maps, bukan bukti fiturnya ada.')
        for kata in KATA_KUNCI
    ],
    _k("meta", "catatan_cek", 40, "Hasil python -m scraper periksa: harga yang berubah saat foto menu dibaca ulang, atau yang perlu dicek."),
    _k("meta", "ditemukan_via", 28, "Semua kata kunci pencarian yang menemukan kafe ini."),
    _k("meta", "wilayah_dicari", 26),
    _k("meta", "tanggal_ambil", 17, "Waktu data diambil."),
]
NAMA_KOLOM = [k["nama"] for k in KOLOM]
_INFO = {k["nama"]: k for k in KOLOM}


def _format(nama: str):
    if nama.endswith(("_buka", "_tutup")):
        return "[h]:mm"
    if nama in ("lat", "lng"):
        return "0.000000"
    if nama.startswith("harga_"):
        return "#,##0"
    if nama == "jarak_km":
        return "0.00"
    return None


def urutan_kolom(baris: list[dict], tambahan=()) -> list[str]:
    """Kolom baku yang terisi (jarak_km hanya bila ada) + kolom lain yang muncul di data, sesuai urutan KOLOM."""
    ada = set().union(*(b.keys() for b in baris)) if baris else set()
    kolom = [n for n in NAMA_KOLOM if n != "jarak_km" or any(b.get("jarak_km") is not None for b in baris)]
    lain = sorted(ada - set(NAMA_KOLOM) - set(tambahan))
    return kolom + lain + [t for t in tambahan if t in ada]


def tambah_sheet(wb: Workbook, judul: str, baris: list[dict], kolom: list[str]):
    ws = wb.create_sheet(judul[:31])
    ws.append(kolom)
    for b in baris:
        ws.append([b.get(k) for k in kolom])
        r = ws.max_row
        if b.get("link_maps") and "link_maps" in kolom:
            # Isi sel = URL itu sendiri (bukan teks "Buka di Maps"), supaya pandas di SPK bisa membaca tautan tempatnya.
            sel = ws.cell(r, kolom.index("link_maps") + 1)
            sel.value, sel.hyperlink, sel.style = b["link_maps"], b["link_maps"], "Hyperlink"
        if b.get("foto") and "foto" in kolom:
            sel = ws.cell(r, kolom.index("foto") + 1)
            sel.hyperlink, sel.style = "foto/" + str(b["foto"]), "Hyperlink"
        if b.get("foto_menu") and "foto_menu" in kolom:
            # Tautan relatif ke folder menu/ di sebelah file Excel: klik membuka foto menu pertama.
            sel = ws.cell(r, kolom.index("foto_menu") + 1)
            sel.hyperlink, sel.style = "menu/" + str(b["foto_menu"]).split(", ")[0], "Hyperlink"

    for i, nama in enumerate(kolom, start=1):
        huruf = get_column_letter(i)
        info = _INFO.get(nama, {"grup": "meta", "lebar": max(12, len(nama) + 2), "catatan": None})
        ws.column_dimensions[huruf].width = info["lebar"]
        fmt = _format(nama)
        if fmt:
            for sel in ws[huruf][1:]:
                sel.number_format = fmt
        head = ws.cell(1, i)
        head.font = Font(bold=True, color="FFFFFF")
        head.fill = PatternFill("solid", fgColor=WARNA[info["grup"]])
        head.alignment = Alignment(vertical="center")
        if info["catatan"]:
            head.comment = Comment(info["catatan"], "scraper")
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "B2"  # nama kafe dan judul kolom tetap terlihat saat menggulir
    ws.auto_filter.ref = f"A1:{get_column_letter(len(kolom))}{max(1, ws.max_row)}"
    return ws


def tulis_excel(path, baris: list[dict], tambahan=(), sheet_lain=None, kolom_dari=None):
    """Sheet `Data` (nama yang dicari SPK), lalu sheet tambahan {judul: baris} dengan kolom yang sama.
    `kolom_dari`: baris penentu kolom (bawaan `baris`), agar sheet Data tetap lengkap kolomnya walau kosong."""
    wb = Workbook()
    wb.remove(wb.active)
    kolom = urutan_kolom(kolom_dari if kolom_dari is not None else baris, tambahan)
    tambah_sheet(wb, "Data", baris, kolom)
    for judul, isi in (sheet_lain or {}).items():
        tambah_sheet(wb, judul, isi, kolom)
    wb.save(path)
