"""Menggabungkan semua hasil pencarian menjadi data induk yang dibaca SPK.

Keluaran:
    data/kafe.xlsx  (+ data/foto/)            data induk: semua kafe tanpa duplikat, sheet Data
    data/hasil/gabungan-per-kabupaten.xlsx    ringkasan + satu sheet per kabupaten, untuk dibaca manusia

Sumber: data induk yang sudah ada + semua pencarian di data/hasil/<nama>/ + folder tambahan (--dari, mis. hasil
scraper Node lama). Tempat yang muncul di beberapa sumber dijadikan satu baris: data dari berkas terbaru dipakai,
kolom kosong diisi dari berkas lama, kata kunci dan kolom tema_* digabung. Kabupaten diambil dari alamat asli;
alamat tanpa kabupaten ditebak dari kode pos yang sama di tempat lain (kolom kabupaten_ditebak).
"""
import re
import shutil
from datetime import datetime, time, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .excel import tambah_sheet, tulis_excel, urutan_kolom
from .parse import kunci_tempat, normal_wilayah, parse_wilayah
from .pengaturan import FOTO_INDUK, HASIL, INDUK, MENU_INDUK, berkas_foto_menu, foto_menu_tersimpan, nama_foto_menu, simpan_foto_menu

NAMA_RINGKASAN = "gabungan-per-kabupaten.xlsx"
_EPOCH = datetime(1899, 12, 30)
TAMBAHAN = ("sumber_file", "kabupaten_ditebak", "harga_dicoba")


def _polos(v, kolom):
    """Nilai sel openpyxl -> nilai polos. Jam jadi pecahan hari supaya format [h]:mm tetap benar."""
    if kolom.endswith(("_buka", "_tutup")):
        if isinstance(v, datetime):
            return (v - _EPOCH).total_seconds() / 86400
        if isinstance(v, time):
            return (v.hour * 3600 + v.minute * 60 + v.second) / 86400
        if isinstance(v, timedelta):
            return v.total_seconds() / 86400
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, str) and not v.strip():
        return None
    return v


def _cari_berkas(folder_tambahan):
    """Data induk + semua Excel pencarian + folder tambahan, terbaru dulu."""
    berkas = [p for p in HASIL.glob("*/*.xlsx")]
    for f in folder_tambahan:
        berkas += [p for p in Path(f).glob("*.xlsx") if not p.name.startswith("~$") and p.name != NAMA_RINGKASAN]
    berkas = [p for p in berkas if not re.match(r"gym-", p.name, re.I)]  # data non-kafe
    berkas = sorted(berkas, key=lambda p: p.stat().st_mtime, reverse=True)
    # Data induk paling akhir: isinya sudah gabungan lama, jadi hanya mengisi yang belum ada di pencarian baru.
    return berkas + ([INDUK] if INDUK.is_file() else [])


def _cari_foto(berkas: Path, sub: str, nama: str):
    """Foto ada di <folder xlsx>/<sub> (hasil Python, data induk) atau <folder xlsx>/<nama xlsx>/<sub> (hasil Node lama)."""
    for p in (berkas.parent / sub / nama, berkas.parent / berkas.stem / sub / nama):
        if p.is_file():
            return p
    return None


SHEET_MENTAH = "Data Mentah"  # semua kafe; sheet "Data" data induk hanya berisi yang lengkap


def baca_berkas(berkas: Path) -> list[dict]:
    """Baris sheet Data Mentah (data induk), Data (atau 'Data Bersih' berkas lama) sebagai dict, sudah dirapikan. Kunci '_...' = data bantu."""
    wb = load_workbook(berkas, data_only=True)
    nama = next((n for n in (SHEET_MENTAH, "Data", "Data Bersih") if n in wb.sheetnames), None)
    ws = wb[nama] if nama else None
    if ws is None:
        print(f"Lewati {berkas.name}: tidak ada sheet Data")
        return []
    it = ws.iter_rows()
    header = [str(c.value) for c in next(it)]
    rows = []
    for sel in it:
        r = {}
        for h, c in zip(header, sel):
            r[h] = c.hyperlink.target if h == "link_maps" and c.hyperlink else _polos(c.value, h)
        if not r.get("nama_maps"):
            continue
        r.pop("wilayah", None)  # kolom berkas sangat lama; diganti kecamatan/kabupaten dari alamat
        if (not r.get("kabupaten") or "tidak diketahui" in str(r["kabupaten"]).lower()) and r.get("alamat"):
            r["kecamatan"], r["kabupaten"] = parse_wilayah(r["alamat"])
        hmin, hmax = r.get("harga_min"), r.get("harga_max")
        if isinstance(hmin, (int, float)) and isinstance(hmax, (int, float)) and hmin < 1000 <= hmax:
            r["harga_min"] = 0  # aturan sekarang: "Rp 1–25.000" disimpan 0–25.000
        r["_foto"] = _cari_foto(berkas, "foto", r["foto"]) if r.get("foto") else None
        for m in ("americano", "latte"):
            s = r.get(f"sumber_{m}")
            r[f"_menu_{m}"] = _cari_foto(berkas, "menu", s) if s else None
        r.setdefault("sumber_file", berkas.name)
        rows.append(r)
    return rows


def _kunci(r):
    return kunci_tempat(r["link_maps"]) if r.get("link_maps") else f"{r['nama_maps']}|{r.get('alamat')}".lower()


def baca_semua(folder_tambahan=()):
    per_tempat, dibaca, berkas_list = {}, 0, _cari_berkas(folder_tambahan)
    for berkas in berkas_list:
        for r in baca_berkas(berkas):
            dibaca += 1
            ada = per_tempat.get(_kunci(r))
            if ada is None:
                per_tempat[_kunci(r)] = r
                continue
            # Sudah ada dari berkas yang lebih baru: isi yang kosong, gabungkan kata kunci, tema, dan asal berkas.
            for k, v in r.items():
                if k.startswith("tema_"):
                    if v == "Ya":
                        ada[k] = "Ya"
                elif k == "sumber_file":
                    asal = dict.fromkeys(x for x in f"{ada.get(k) or ''}, {v or ''}".split(", ") if x)
                    ada[k] = ", ".join(asal)
                elif ada.get(k) in (None, "") and v not in (None, ""):
                    ada[k] = v
            via = dict.fromkeys(x for x in f"{ada.get('ditemukan_via') or ''}, {r.get('ditemukan_via') or ''}".split(", ") if x)
            ada["ditemukan_via"] = ", ".join(via)
    return list(per_tempat.values()), dibaca, len(berkas_list)


def tebak_kabupaten(rows):
    """Alamat tanpa kabupaten: ambil kabupaten terbanyak dari tempat lain dengan kode pos yang sama."""
    def kode_pos(a):
        m = re.findall(r"\b\d{5}\b", str(a or ""))
        return m[-1] if m else None

    per_pos = {}
    for r in rows:
        if r.get("kabupaten") and not r.get("kabupaten_ditebak") and kode_pos(r.get("alamat")):
            hitung = per_pos.setdefault(kode_pos(r["alamat"]), {})
            hitung[r["kabupaten"]] = hitung.get(r["kabupaten"], 0) + 1
    for r in rows:
        if r.get("kabupaten"):
            continue
        hitung = per_pos.get(kode_pos(r.get("alamat")))
        if hitung:
            r["kabupaten"] = max(hitung, key=hitung.get)
            r["kabupaten_ditebak"] = "Ya (dari kode pos)"


def _salin(src, folder: Path):
    if not src:
        return
    folder.mkdir(parents=True, exist_ok=True)
    tujuan = folder / Path(src).name
    if Path(src).resolve() != tujuan.resolve() and not tujuan.exists():
        shutil.copy2(src, tujuan)


def foto_menu(b: dict):
    """Nama file foto menu kafe ini di data/menu: yang diambil lewat menu Admin dulu, lalu sumber harga Gemini."""
    nama = [p.name for p in berkas_foto_menu(b.get("link_maps"))]
    for kolom in ("sumber_americano", "sumber_latte"):
        n = b.get(kolom)
        if n and n not in nama and (MENU_INDUK / str(n)).is_file():
            nama.append(str(n))
    return ", ".join(nama) or None


MODEL_MANUAL = "Admin (manual)"


def _harga_manual() -> dict:
    """Harga yang diisi lewat menu Admin (data/harga_manual.csv), {id: {harga_americano, harga_latte}}."""
    import csv

    berkas = INDUK.parent / "harga_manual.csv"
    if not berkas.is_file():
        return {}
    with berkas.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r.get("id")}


def _terapkan_manual(b: dict, manual: dict):
    """Harga Admin menang atas OCR/Gemini, supaya Excel sama dengan yang dihitung SPK. Harga Admin yang sudah dihapus
    di menu Admin ikut dihapus dari Excel."""
    m = manual.get(kunci_tempat(b["link_maps"])) if b.get("link_maps") else None
    if m:
        for kolom in ("harga_americano", "harga_latte"):
            v = str(m.get(kolom) or "").strip()
            b[kolom] = int(float(v)) if v else None
        b["model_harga"] = MODEL_MANUAL
    elif b.get("model_harga") == MODEL_MANUAL:
        b["harga_americano"] = b["harga_latte"] = b["model_harga"] = None


def kelengkapan(b: dict) -> str:
    kurang = [nama for kolom, nama in (("foto", "foto kafe"), ("foto_menu", "foto menu"),
                                       ("harga_americano", "harga Americano"), ("harga_latte", "harga Latte"))
              if not b.get(kolom)]
    return "Lengkap" if not kurang else "Kurang: " + ", ".join(kurang)


def tulis_induk(rows):
    """Tulis data/kafe.xlsx dan salin foto kafe ke data/foto (foto menu ke data/menu, tidak ikut git)."""
    for r in rows:
        _salin(r.get("_foto"), FOTO_INDUK)
        for m in ("americano", "latte"):
            _salin(r.get(f"_menu_{m}"), MENU_INDUK)
    manual = _harga_manual()
    baris = []
    for r in sorted(rows, key=lambda x: (str(x.get("kabupaten") or "~"), str(x.get("kecamatan") or ""), str(x["nama_maps"]))):
        b = {k: v for k, v in r.items() if not k.startswith("_")}
        if b.get("foto") and not (FOTO_INDUK / str(b["foto"])).is_file():
            b["foto"] = None  # nama foto tanpa berkasnya hanya membuat SPK mencari gambar yang tidak ada
        b["foto_menu"] = foto_menu(b)
        _terapkan_manual(b, manual)
        b["kelengkapan"] = kelengkapan(b)
        baris.append(b)
    INDUK.parent.mkdir(parents=True, exist_ok=True)
    # Sheet "Data" (dibaca SPK) = hanya kafe lengkap (foto kafe, foto menu, harga Americano dan Latte terisi semua).
    # Sheet "Data Mentah" = semua kafe; inilah yang dibaca ulang scraper (isi-harga, periksa, gabung).
    tulis_excel(INDUK, [b for b in baris if b["kelengkapan"] == "Lengkap"], TAMBAHAN, {SHEET_MENTAH: baris},
                kolom_dari=baris)
    return baris


def tulis_ringkasan(baris):
    grup = {}
    for r in baris:
        nama = r.get("kabupaten") or "Tidak diketahui"
        g = grup.setdefault(normal_wilayah(nama) or "tidak diketahui", {"nama": nama, "rows": []})
        g["rows"].append(r)
    daftar = sorted(grup.values(), key=lambda g: -len(g["rows"]))
    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan"
    ws.append(["kabupaten_kota", "jumlah_kafe", "harga_americano_ada", "kecamatan"])
    for g in daftar:
        kec = sorted({str(r["kecamatan"]) for r in g["rows"] if r.get("kecamatan")})
        ws.append([g["nama"], len(g["rows"]), sum(1 for r in g["rows"] if r.get("harga_americano")), ", ".join(kec)])
        tambah_sheet(wb, g["nama"], g["rows"], urutan_kolom(g["rows"], TAMBAHAN))
    for kol, lebar in zip("ABCD", (30, 14, 20, 80)):
        ws.column_dimensions[kol].width = lebar
    HASIL.mkdir(parents=True, exist_ok=True)
    wb.save(HASIL / NAMA_RINGKASAN)
    return daftar


def gabung(folder_tambahan=()):
    rows, dibaca, n_berkas = baca_semua(folder_tambahan)
    tebak_kabupaten(rows)
    baris = tulis_induk(rows)
    daftar = tulis_ringkasan(baris)
    return daftar, len(rows), dibaca, n_berkas


def isi_harga_induk(maks=None, lapor=print, baca_harga="ocr"):
    """Baca harga Americano/Latte dari foto menu untuk kafe di data induk yang belum pernah dicoba, lalu simpan.

    Foto menu yang sudah ada di data/menu dibaca langsung; yang belum ada diambil dulu dari Google Maps.
    """
    from .peramban import isi_harga_kosong

    if not INDUK.is_file():
        raise FileNotFoundError(f"Belum ada data induk {INDUK}. Jalankan dulu: python -m scraper gabung")
    rows = baca_berkas(INDUK)
    for r in rows:
        r["_harga_dicoba"] = r.get("harga_dicoba") == "Ya"
    ringkas = isi_harga_kosong(rows, maks, lapor, baca_harga, foto_tersimpan=lambda r: foto_menu_tersimpan(r.get("link_maps")))
    for r in rows:
        if "_menu_foto" in r:  # foto menu yang baru dibaca: sisakan halaman kopi saja
            simpan_foto_menu(r["link_maps"], r["_menu_foto"])
            r.pop("_menu_foto")
        if r.get("_harga_dicoba"):
            r["harga_dicoba"] = "Ya"
        for m in ("americano", "latte"):
            if r.get(f"_sumber_{m}"):
                r[f"sumber_{m}"] = nama_foto_menu(r["link_maps"], r[f"_sumber_{m}"])
            r[f"_menu_{m}"] = None
    baris = tulis_induk(rows)
    tulis_ringkasan(baris)
    return ringkas
