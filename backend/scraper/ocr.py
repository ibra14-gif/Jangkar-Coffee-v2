"""Membaca harga Americano dan Café Latte dari foto menu dengan OCR lokal (RapidOCR), tanpa Gemini dan tanpa kuota.

OCR mengubah foto jadi kotak-kotak teks berkoordinat. Harga dicari dengan aturan sederhana:
- Item Americano: teks yang isinya hanya "americano"/"long black" (+ hot/ice). Bila tidak ada, "black"/"kopi hitam"
  dipakai sebagai cadangan. Item berperisa (Americano Lemon, dsb.) dilewati karena berisi kata lain.
- Item Latte: teks yang isinya hanya "latte"/"cafe latte"/"caffe latte" (+ hot/ice); "white" dipakai bila tidak ada
  latte (sebagian kafe menulis Black/White untuk Americano/Latte).
- Harganya = angka harga pertama di baris yang sama di sebelah kanan item (kolom Regular sebelum Large), atau angka
  di teks yang sama ("Black 23K"). "23K"/"23.000"/"23" -> 23000. Bila item muncul beberapa kali, diambil yang termurah.
Hasilnya tebakan mesin: admin memeriksanya di menu Admin (sumber 'OCR').

Butuh paket opsional `rapidocr` + `onnxruntime` (lihat requirements-scraper.txt). Tanpa paket itu, tersedia() = False
dan scraper tetap jalan tanpa membaca harga.
"""
import io
import re
from concurrent.futures import Future, ThreadPoolExecutor

MODEL = "OCR lokal (RapidOCR)"
_AMERICANO = re.compile(r"^(americano|caffe americano|cafe americano|long black)$")
# Cadangan bila menu tidak punya Americano: sebagian kafe menulis Black/White untuk Americano/Latte.
_HITAM = re.compile(r"^(black|black coffee|kopi hitam)$")
_LATTE = re.compile(r"^(latte|caffe latte|caffè latte|cafe latte|café latte|coffee latte|coffe latte|kopi latte)$")
_WHITE = re.compile(r"^(white|flat white)$")
# Angka harga tidak boleh menempel pada huruf ("U60" salah baca OCR), kecuali diawali "Rp".
_HARGA = re.compile(r"(?:(?<![\w.,])rp\.?\s*|(?<![\w.,]))(\d{1,3}(?:[.,]\d{3})?|\d{4,6})\s*(k|rb|ribu)?(?![\d])", re.I)

_mesin = None
_pekerja = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr")


def tersedia() -> bool:
    try:
        import rapidocr  # noqa: F401
        return True
    except ImportError:
        try:
            import rapidocr_onnxruntime  # noqa: F401
            return True
        except ImportError:
            return False


def _ocr():
    global _mesin
    if _mesin is None:
        try:
            from rapidocr import RapidOCR
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR
        _mesin = RapidOCR()
    return _mesin


def kotak_teks(isi: bytes) -> list[tuple[float, float, float, float, str]]:
    """OCR satu foto -> [(x0, y0, x1, y1, teks)]. Mendukung RapidOCR v3 (objek hasil) dan v1 (tuple)."""
    from PIL import Image

    gambar = Image.open(io.BytesIO(isi)).convert("RGB")
    import numpy as np

    hasil = _ocr()(np.array(gambar))
    if hasattr(hasil, "txts"):
        baris = zip(hasil.boxes if hasil.boxes is not None else [], hasil.txts or [])
    else:
        baris = ((b[0], b[1]) for b in (hasil[0] or []))
    keluar = []
    for kotak, teks in baris:
        xs = [p[0] for p in kotak]
        ys = [p[1] for p in kotak]
        keluar.append((min(xs), min(ys), max(xs), max(ys), str(teks)))
    return keluar


def _normal(teks: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zé ]", " ", teks.lower())).strip()


def _inti(teks: str) -> str:
    """'Ice Americano' -> 'americano', 'Hot Cafe Latte' -> 'cafe latte' (kata suhu dibuang, kecuali yang jadi nama)."""
    kata = [k for k in _normal(teks).split() if k not in {"hot", "ice", "iced", "cold", "panas", "dingin", "es"}]
    return " ".join(kata)


def _rapikan(teks: str) -> str:
    """Titik-titik pengisi ('Americano ....12K') jadi spasi; huruf I/l yang dibaca OCR sebagai angka 1 ('I8K') diperbaiki."""
    t = re.sub(r"\.{2,}|…", " ", teks)
    return re.sub(r"(?<![A-Za-z])[Il](?=\d|[0-9]?[kK]\b)", "1", t)


def nilai_harga(teks: str):
    """'23K' -> 23000, '23.000' -> 23000, '23' -> 23000, '12|14' -> 12000 (ukuran terkecil). None bila bukan harga."""
    teks = _rapikan(teks)
    m = _HARGA.search(teks.replace(" ", "") if re.fullmatch(r"[\d\s.,kKrbRp]+", teks) else teks)
    if not m:
        return None
    angka, satuan = m.group(1), m.group(2)
    n = int(re.sub(r"[.,]", "", angka))
    if satuan or n < 1000:
        n *= 1000
    return n if 5_000 <= n <= 100_000 else None


def _harga_di_baris(item, semua):
    """Harga pertama di kanan item pada baris yang sama (kolom Regular sebelum Large)."""
    x0, y0, x1, y1, teks = item
    sendiri = re.sub(r"(?i)" + r"\b(americano|long black|black|kopi hitam|latte|white|caf[eé]|caffe|coffee|hot|ice|iced)\b", "", teks)
    if nilai_harga(sendiri):
        return nilai_harga(sendiri)
    tengah, tinggi = (y0 + y1) / 2, max(1.0, y1 - y0)
    kanan = [
        k for k in semua
        if k is not item and k[0] >= x1 - 2 and abs((k[1] + k[3]) / 2 - tengah) <= 0.6 * tinggi and nilai_harga(k[4])
    ]
    kanan.sort(key=lambda k: k[0])
    return nilai_harga(kanan[0][4]) if kanan else None


def cari_harga(foto_kotak: list[list[tuple]]) -> dict:
    """foto_kotak[i] = kotak_teks foto ke-(i+1). Hasil: {'americano': {harga, foto_ke, teks} | None, 'latte': ...}."""
    calon = {"americano": [], "hitam": [], "latte": [], "white": []}
    halaman_kopi = set()
    for ke, kotak in enumerate(foto_kotak, start=1):
        for k in kotak:
            # Teks item tanpa angka harga di dalamnya ("Black 23K" -> "black").
            inti = _inti(re.sub(r"(?i)(rp\.?\s*)?\d[\d.,|]*\s*(k|rb|ribu)?", " ", _rapikan(k[4])))
            jenis = ("americano" if _AMERICANO.match(inti) else "hitam" if _HITAM.match(inti) else "latte" if _LATTE.match(inti)
                     else "white" if _WHITE.match(inti) else None)
            if not jenis:
                continue
            if jenis in ("americano", "latte"):  # "Black"/"White" saja belum cukup untuk menyebut halaman kopi
                halaman_kopi.add(ke)
            harga = _harga_di_baris(k, kotak)
            if harga:
                calon[jenis].append({"harga": harga, "foto_ke": ke, "teks": k[4].strip()})
                halaman_kopi.add(ke)

    def termurah(daftar):
        return min(daftar, key=lambda c: c["harga"]) if daftar else None

    def pilih(utama, cadangan, ke=None):
        di = lambda j: [c for c in calon[j] if ke is None or c["foto_ke"] == ke]  # noqa: E731
        return termurah(di(utama)) or termurah(di(cadangan))

    # Americano dan Latte biasanya ada di satu lembar menu kopi yang sama: pakai lembar itu saja, dan ambil kedua
    # harga dari sana. Bila ada beberapa, utamakan yang menulis "Americano"/"Latte" asli (bukan Black/White).
    lembar_a = {c["foto_ke"] for c in calon["americano"] + calon["hitam"]}
    lembar_l = {c["foto_ke"] for c in calon["latte"] + calon["white"]}
    lengkap = sorted(lembar_a & lembar_l)
    if lengkap:
        def nilai(ke):
            a, lt = pilih("americano", "hitam", ke), pilih("latte", "white", ke)
            return (-(a in calon["americano"]) - (lt in calon["latte"]), a["harga"], ke)

        ke = min(lengkap, key=nilai)
        return {"americano": pilih("americano", "hitam", ke), "latte": pilih("latte", "white", ke), "foto_kopi": [ke]}
    # Tidak ada lembar yang memuat keduanya: lembar Americano dan lembar Latte masing-masing (paling banyak 2 lembar).
    a, lt = pilih("americano", "hitam"), pilih("latte", "white")
    lembar = sorted({c["foto_ke"] for c in (a, lt) if c})
    if not lembar and halaman_kopi:  # menu kopi tanpa harga terbaca: simpan satu lembarnya untuk dicek admin
        lembar = [min(halaman_kopi)]
    return {"americano": a, "latte": lt, "foto_kopi": lembar}


def baca(fotos: list[bytes]):
    """Hasil seperti gemini.baca(): {americano, latte, pajak, model, foto_kopi} (item {harga, foto_ke, varian, teks}).

    `foto_kopi` = nomor foto (mulai 1) yang memuat Americano/Latte: hanya foto ini yang disimpan scraper.
    """
    if not fotos:
        return None
    h = cari_harga([kotak_teks(f) for f in fotos])
    ubah = lambda c: c and {"harga": c["harga"], "foto_ke": c["foto_ke"], "varian": "tidak_jelas", "teks": c["teks"]}  # noqa: E731
    return {"americano": ubah(h["americano"]), "latte": ubah(h["latte"]), "pajak": "tidak_diketahui", "model": MODEL,
            "foto_kopi": h["foto_kopi"]}


def antre(fotos: list[bytes]) -> Future:
    """OCR di thread latar (satu per satu), supaya browser bisa terus membaca kafe berikutnya."""
    return _pekerja.submit(baca, fotos)
