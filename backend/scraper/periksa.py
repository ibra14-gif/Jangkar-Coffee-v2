"""Memeriksa ulang dan melengkapi data induk (data/kafe.xlsx) untuk empat isian utama:

    1. foto kafe       foto utama dari Google Maps (data/foto/)
    2. foto menu       SATU lembar menu yang memuat Americano dan Café Latte (data/menu/)
    3. harga Americano dibaca OCR dari lembar itu
    4. harga Latte     dibaca OCR dari lembar yang sama

- Semua foto menu yang sudah tersimpan dibaca ulang dengan OCR (termasuk foto sumber harga Gemini lama), dipangkas
  menjadi lembar kopi saja, dan harganya disamakan. Harga yang berubah dicatat di kolom catatan_cek.
- Bila OCR tidak menemukan apa pun, foto dan harga lama dibiarkan (dicatat "OCR tidak menemukan").
- Kafe tanpa foto utama dibuka lagi di Google Maps untuk mengambilnya (opsional, butuh Chrome scraper).
- Hasil: data/kafe.xlsx diperbarui (kolom kelengkapan) dan data/hasil/cek-kafe.xlsx berisi gambar kecil foto kafe
  dan foto menu di sebelah harganya, untuk diperiksa dengan mata.
"""
import io
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as GambarExcel
from openpyxl.styles import Alignment, Font, PatternFill

from .gabung import baca_berkas, kelengkapan, tulis_induk, tulis_ringkasan
from .pengaturan import FOTO_INDUK, HASIL, INDUK, MENU_INDUK, berkas_foto_menu, foto_nama, nama_foto_menu, simpan_foto_menu

NAMA_CEK = "cek-kafe.xlsx"


def _foto_menu_lama(r) -> list[Path]:
    """Foto menu tersimpan: menu-<id>-NN.jpg, atau foto sumber harga Gemini lama (<nama>-americano/latte.jpg)."""
    baru = berkas_foto_menu(r.get("link_maps"))
    if baru:
        return baru
    lama = []
    for kolom in ("sumber_americano", "sumber_latte"):
        n = r.get(kolom)
        if n and (MENU_INDUK / str(n)).is_file() and MENU_INDUK / str(n) not in lama:
            lama.append(MENU_INDUK / str(n))
    return lama


def periksa_menu(rows, lapor=print) -> dict:
    """Baca ulang semua foto menu tersimpan dengan OCR; sisakan lembar Americano/Latte dan perbarui harganya."""
    from . import ocr

    if not ocr.tersedia():
        raise RuntimeError("OCR belum terpasang: pip install -r requirements-scraper.txt")
    target = [r for r in rows if r.get("link_maps") and _foto_menu_lama(r)]
    ringkas = {"dibaca": 0, "harga_baru": 0, "harga_berubah": 0, "tidak_ketemu": 0}
    for i, r in enumerate(target, start=1):
        berkas = _foto_menu_lama(r)
        lapor(f"Memeriksa foto menu {i}/{len(target)}: {r['nama_maps']} ({len(berkas)} lembar)")
        fotos = [p.read_bytes() for p in berkas]
        h = ocr.baca(fotos) or {}
        ringkas["dibaca"] += 1
        a, lt = h.get("americano"), h.get("latte")
        if not a and not lt:
            ringkas["tidak_ketemu"] += 1
            r["catatan_cek"] = "OCR tidak menemukan Americano/Latte di foto menu; harga lama dibiarkan, periksa di Admin"
            continue
        lembar = h["foto_kopi"]
        catatan = []
        for nama, baru in (("americano", a), ("latte", lt)):
            lamanya = r.get(f"harga_{nama}")
            nilai = baru["harga"] if baru else None
            if lamanya and nilai and int(lamanya) != nilai:
                catatan.append(f"{nama} sebelumnya {int(lamanya)} ({r.get('model_harga') or 'tidak diketahui'})")
                ringkas["harga_berubah"] += 1
            elif not lamanya and nilai:
                ringkas["harga_baru"] += 1
            r[f"harga_{nama}"] = nilai
            r[f"varian_{nama}"] = baru["varian"] if baru else None
            r[f"sumber_{nama}"] = nama_foto_menu(r["link_maps"], lembar.index(baru["foto_ke"]) + 1) if baru else None
        r["model_harga"] = ocr.MODEL
        r["harga_dicoba"] = "Ya"
        r["catatan_cek"] = "; ".join(catatan) or None
        # Simpan hanya lembar kopi; foto lama (termasuk salinan sumber Gemini) dihapus.
        for p in berkas:
            if not p.name.startswith("menu-"):
                p.unlink(missing_ok=True)
        r["_menu_americano"] = r["_menu_latte"] = None  # rujukan ke foto sumber lama yang baru dihapus
        simpan_foto_menu(r["link_maps"], [fotos[k - 1] for k in lembar])
    return ringkas


def lengkapi_foto_kafe(rows, maks=None, lapor=print) -> int:
    """Ambil foto utama dari Google Maps untuk kafe yang belum punya. Mengembalikan jumlah yang berhasil."""
    from .peramban import foto_utama_kafe

    kurang = [r for r in rows if r.get("link_maps") and not (r.get("foto") and (FOTO_INDUK / str(r["foto"])).is_file())]
    kurang = kurang[:maks] if maks else kurang
    lapor(f"{len(kurang)} kafe belum punya foto kafe.")
    hasil = foto_utama_kafe([r["link_maps"] for r in kurang], lapor)
    FOTO_INDUK.mkdir(parents=True, exist_ok=True)
    for r in kurang:
        isi = hasil.get(r["link_maps"])
        if isi:
            nama = foto_nama(r["nama_maps"], r["link_maps"])
            (FOTO_INDUK / nama).write_bytes(isi)
            r["foto"] = nama
            r["_foto"] = FOTO_INDUK / nama
    return len(hasil)


def _kecil(path: Path, ukuran=(110, 150)):
    from PIL import Image

    g = Image.open(path).convert("RGB")
    g.thumbnail(ukuran)
    buf = io.BytesIO()
    g.save(buf, "JPEG", quality=70)
    buf.seek(0)
    gambar = GambarExcel(buf)
    gambar.width, gambar.height = g.size
    return gambar


def tulis_cek_bergambar(baris) -> Path:
    """data/hasil/cek-kafe.xlsx: satu baris per kafe dengan gambar kecil foto kafe dan foto menu di sebelah harganya."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Cek"
    judul = ["nama_maps", "kabupaten", "kecamatan", "foto kafe", "foto menu", "harga_americano", "harga_latte",
             "kelengkapan", "model_harga", "catatan_cek", "link_maps"]
    ws.append(judul)
    for i, lebar in enumerate((34, 20, 16, 17, 17, 16, 13, 34, 22, 40, 14), start=1):
        ws.column_dimensions[chr(64 + i)].width = lebar
    for b in sorted(baris, key=lambda x: (x.get("kelengkapan") != "Lengkap", str(x.get("kabupaten")), str(x["nama_maps"]))):
        ws.append([b["nama_maps"], b.get("kabupaten"), b.get("kecamatan"), None, None, b.get("harga_americano"),
                   b.get("harga_latte"), b.get("kelengkapan"), b.get("model_harga"), b.get("catatan_cek"), None])
        r = ws.max_row
        ada_gambar = False
        if b.get("foto") and (FOTO_INDUK / str(b["foto"])).is_file():
            ws.add_image(_kecil(FOTO_INDUK / str(b["foto"])), f"D{r}")
            ada_gambar = True
        menu = [n for n in str(b.get("foto_menu") or "").split(", ") if n and (MENU_INDUK / n).is_file()]
        if menu:
            ws.add_image(_kecil(MENU_INDUK / menu[0]), f"E{r}")
            ada_gambar = True
        if ada_gambar:
            ws.row_dimensions[r].height = 118
        for kolom in ("F", "G"):
            ws[f"{kolom}{r}"].number_format = "#,##0"
        if b.get("link_maps"):
            ws[f"K{r}"].value, ws[f"K{r}"].hyperlink, ws[f"K{r}"].style = "Buka di Maps", b["link_maps"], "Hyperlink"
        for sel in ws[r]:
            sel.alignment = Alignment(vertical="center", wrap_text=True)
        warna = "DCFCE7" if b.get("kelengkapan") == "Lengkap" else "FEF3C7"
        ws[f"H{r}"].fill = PatternFill("solid", fgColor=warna)
    for sel in ws[1]:
        sel.font = Font(bold=True, color="FFFFFF")
        sel.fill = PatternFill("solid", fgColor="B91C1C")
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:K{ws.max_row}"
    HASIL.mkdir(parents=True, exist_ok=True)
    out = HASIL / NAMA_CEK
    wb.save(out)
    return out


def periksa(ambil_foto=True, maks_foto=None, lapor=print) -> dict:
    if not INDUK.is_file():
        raise FileNotFoundError(f"Belum ada data induk {INDUK}. Jalankan dulu: python -m scraper gabung")
    rows = baca_berkas(INDUK)
    for r in rows:
        r.pop("catatan_cek", None)
    ringkas = periksa_menu(rows, lapor)
    ringkas["foto_baru"] = lengkapi_foto_kafe(rows, maks_foto, lapor) if ambil_foto else 0
    baris = tulis_induk(rows)
    tulis_ringkasan(baris)
    ringkas["cek"] = str(tulis_cek_bergambar(baris))
    ringkas["lengkap"] = sum(1 for b in baris if kelengkapan(b) == "Lengkap")
    ringkas["total"] = len(baris)
    for kolom, nama in (("foto", "foto kafe"), ("foto_menu", "foto menu"), ("harga_americano", "harga Americano"),
                        ("harga_latte", "harga Latte")):
        ringkas[f"ada_{kolom}"] = sum(1 for b in baris if b.get(kolom))
    lapor(f"Selesai. Lengkap {ringkas['lengkap']} dari {ringkas['total']} kafe | foto kafe {ringkas['ada_foto']} | "
          f"foto menu {ringkas['ada_foto_menu']} | Americano {ringkas['ada_harga_americano']} | Latte {ringkas['ada_harga_latte']}")
    lapor(f"Foto menu dibaca ulang: {ringkas['dibaca']} kafe ({ringkas['harga_baru']} harga baru, {ringkas['harga_berubah']} berubah, "
          f"{ringkas['tidak_ketemu']} tidak ketemu). Foto kafe baru: {ringkas['foto_baru']}. Cek bergambar: {ringkas['cek']}")
    return ringkas
