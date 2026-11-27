"""Fungsi murni untuk mengubah teks Google Maps menjadi angka. Tidak membuka browser, jadi mudah diuji.

Nilai yang tidak terbaca dikembalikan sebagai None (sel kosong di Excel).
"""
import math
import re

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

# Aplikasi ini khusus kafe. Kata kunci dicari berurutan lalu hasilnya digabung tanpa duplikat;
# wilayah ditambahkan di buat_kueri. Tiap kata kunci juga menjadi kolom tema_* (Ya bila kafe muncul di pencarian itu).
KATA_KUNCI = [
    # untuk kerja / nugas
    "cafe untuk nugas", "cafe wifi kencang", "cafe colokan banyak", "coworking cafe", "cafe nyaman buat WFC",
    "cafe tenang", "cafe quiet",
    # untuk nongkrong lama
    "cafe buka 24 jam", "cafe buka sampai malam", "cafe luas", "cafe banyak meja", "cafe ada ruang meeting",
    "cafe murah mahasiswa", "cafe harga terjangkau",
    # suasana
    "cafe aesthetic", "cafe outdoor", "cafe ada AC", "cafe estetik tempat nugas",
]


def kunci_tema(kata: str) -> str:
    """'cafe untuk nugas' -> 'tema_untuk_nugas'."""
    return "tema_" + re.sub(r"\W+", "_", re.sub(r"^cafe ", "", kata))


def jarak_km(lat1, lng1, lat2, lng2) -> float:
    """Jarak garis lurus dua titik di bumi (km), rumus haversine."""
    r = math.radians
    a = math.sin(r(lat2 - lat1) / 2) ** 2 + math.cos(r(lat1)) * math.cos(r(lat2)) * math.sin(r(lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def zoom_untuk_radius(km: float, lat: float) -> float:
    """Zoom Google Maps agar lingkaran berjari-jari `km` kira-kira memenuhi layar (tinggi ~900 px)."""
    m_per_px = (2 * km * 1000) / 900
    z = math.log2((156543.03 * math.cos(math.radians(lat))) / m_per_px)
    return round(min(18, max(10, z)), 1)


def parse_rating(teks):
    """'4,8 (713)' -> (4.8, 713). Titik pada '3.985' adalah pemisah ribuan."""
    m = re.search(r"(\d[.,]\d)\s*\(\s*([\d.,\s]+)\)", teks or "")
    if not m:
        return None, None
    return float(m.group(1).replace(",", ".")), int(re.sub(r"\D", "", m.group(2)))


def parse_koordinat(url):
    """Koordinat tempat dari URL Maps (`!3d..!4d..`, atau `@lat,lng` sebagai cadangan)."""
    s = url or ""
    m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", s) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", s)
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def kunci_tempat(url) -> str:
    """Kunci unik tempat dari URL Maps, untuk membuang duplikat antar kata kunci."""
    s = url or ""
    m = re.search(r"!1s(0x[0-9a-f]+:0x[0-9a-f]+)", s, re.I)
    return m.group(1) if m else s.split("?")[0]


_SATUAN = {"rb": 1e3, "ribu": 1e3, "k": 1e3, "jt": 1e6, "juta": 1e6}


def _rupiah(angka: str, satuan) -> int:
    s = angka.strip()
    # "1.5 jt" memakai titik sebagai desimal, sedangkan "20.000" memakai titik sebagai ribuan.
    if not re.fullmatch(r"\d+\.\d{1,2}", s):
        s = s.replace(".", "")
    return round(float(s.replace(",", ".")) * _SATUAN.get((satuan or "").lower(), 1))


def parse_harga(teks):
    """'Rp 20-40 rb' -> (20000, 40000). (None, None) kalau tidak ada harga.

    Kategori termurah Maps ditulis 'Rp 1–25.000' (artinya sampai 25 rb): angka 1 bukan harga sungguhan, jadi disimpan 0.
    """
    t = teks or ""
    # \b setelah satuan: tanpa itu "k" menangkap huruf K dari kata berikutnya ("Rp 1-25.000 Kedai Kopi").
    r = re.search(
        r"Rp\s?([\d.,]+)\s*(rb|ribu|jt|juta|k)?\b\s*[–—-]\s*(?:Rp\s?)?([\d.,]+)\s*(?:(rb|ribu|jt|juta|k)\b)?", t, re.I
    )
    if r:
        hmin = _rupiah(r.group(1), r.group(2) or r.group(4))
        hmax = _rupiah(r.group(3), r.group(4) or r.group(2))
        if hmin < 1000 <= hmax:
            hmin = 0
        return hmin, hmax
    s = re.search(r"Rp\s?([\d.,]+)\s*(?:(rb|ribu|jt|juta|k)\b)?", t, re.I)
    if s:
        v = _rupiah(s.group(1), s.group(2))
        return v, v
    return None, None


def teks_harga(teks) -> str:
    m = re.search(
        r"Rp\s?[\d.,]+(?:\s*(?:rb|ribu|jt|juta|k)\b)?(?:\s*[–—-]\s*(?:Rp\s?)?[\d.,]+(?:\s*(?:rb|ribu|jt|juta|k)\b)?)?",
        teks or "", re.I,
    )
    return m.group(0) if m else ""


def _jam(s):
    m = re.search(r"(\d{1,2})[.:](\d{2})", s)
    return (int(m.group(1)) * 60 + int(m.group(2))) / 1440 if m else None


def parse_hari(items):
    """Jam sebagai pecahan hari (08.00 = 0.3333). Tutup lewat tengah malam dihitung di atas 1 (02.00 = 1.0833 = 26:00)."""
    teks = re.sub(r"\s+", " ", " ".join(items)).strip()
    kosong = {"raw": teks, "buka": None, "tutup": None, "h24": False}
    if not teks:
        return kosong
    if re.search(r"24 jam", teks, re.I):
        return {"raw": "Buka 24 jam", "buka": 0.0, "tutup": 1.0, "h24": True}
    if re.match(r"tutup", teks, re.I):
        return {**kosong, "raw": "Tutup"}
    rentang = []
    for a, b in re.findall(r"(\d{1,2}[.:]\d{2})\s*[–—-]\s*(\d{1,2}[.:]\d{2})", teks):
        ja, jb = _jam(a), _jam(b)
        if ja is not None and jb is not None:
            rentang.append((ja, jb))
    if not rentang:
        return kosong
    buka = min(a for a, _ in rentang)
    tutup = max(b + 1 if b <= a else b for a, b in rentang)
    return {"raw": teks, "buka": buka, "tutup": tutup, "h24": buka == 0 and tutup == 1}


def parse_jam(baris, teks_cadangan=""):
    """`baris` = [{"hari": "Senin", "items": ["08.00–23.00"]}, ...] -> (per_hari, buka_24_jam, jam_teks)."""
    per_hari = {}
    for h in HARI:
        b = next((x for x in baris if (x.get("hari") or "").lower() == h.lower()), None)
        per_hari[h] = parse_hari(b["items"]) if b else {"raw": "", "buka": None, "tutup": None, "h24": False}
    ada = [h for h in HARI if per_hari[h]["raw"]]
    if ada:
        buka24 = "Ya" if all(per_hari[h]["h24"] for h in ada) else "Tidak"
    else:
        buka24 = "Ya" if re.search(r"Buka 24 jam", teks_cadangan or "", re.I) else ""
    return per_hari, buka24, "; ".join(f"{h} {per_hari[h]['raw']}" for h in ada)


def parse_wilayah(alamat):
    """Kecamatan dan kabupaten/kota asli tempat dari alamat Maps -> (kecamatan, kabupaten).

    Mengenali "Kec. Ceper, Kabupaten Klaten", "Kec.Depok, Kab.Sleman" (tanpa spasi), dan alamat versi Inggris
    "..., Depok, Sleman Regency, ..." / "..., Laweyan, Surakarta City, ...". "Kota" tetap butuh spasi
    supaya "Kotagede" tidak terbaca sebagai kota.
    """
    bagian = [s.strip() for s in (alamat or "").split(",")]
    kec = next((s for s in bagian if re.match(r"(Kecamatan\s+|Kec\.\s*)\S", s, re.I)), None)
    kab = next((s for s in reversed(bagian) if re.match(r"(Kabupaten\s+|Kab\.\s*|Kota\s+)\S", s, re.I)), None)
    nama_kec = re.sub(r"^(Kecamatan\s+|Kec\.\s*)", "", kec, flags=re.I).strip() if kec else ""
    if not kab:
        idx = [i for i, s in enumerate(bagian) if re.fullmatch(r"\S.*\s(Regency|City)", s)]
        if idx:
            i = idx[-1]
            nama, jenis = re.fullmatch(r"(.+)\s(Regency|City)", bagian[i]).groups()
            if not nama_kec and i > 0 and not re.search(r"\d|^jl\.?\s|^jalan\s", bagian[i - 1], re.I):
                nama_kec = bagian[i - 1]
            return nama_kec, ("Kabupaten " if jenis == "Regency" else "Kota ") + nama
    return nama_kec, re.sub(r"^Kab\.\s*", "Kabupaten ", kab, flags=re.I).strip() if kab else ""


def normal_wilayah(s) -> str:
    """'Kabupaten Klaten' dan 'klaten' dianggap sama."""
    s = re.sub(r"\b(kecamatan|kec|kabupaten|kab|kota)\b\.?", " ", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def cocok_wilayah(kecamatan_tempat, kabupaten_tempat, kecamatan="", kabupaten="") -> str:
    """Ya / Tidak / Tidak diketahui. 'Tidak' hanya bila alamat jelas menunjuk wilayah lain."""
    hasil = []
    for dicari, punya in ((kecamatan, kecamatan_tempat), (kabupaten, kabupaten_tempat)):
        a, b = normal_wilayah(dicari), normal_wilayah(punya)
        if a and b:
            hasil.append(a == b)
    if not hasil:
        return "Tidak diketahui"
    return "Ya" if all(hasil) else "Tidak"


def parse_makan_di_tempat(label_layanan) -> str:
    """Dari label ikon layanan Maps (hanya muncul setelah login): 'Melayani makan di tempat' -> Ya.

    Tulisan 'Makan di tempat' saja tidak cukup, karena ikon centang atau silang yang menentukan.
    """
    label = next((l for l in label_layanan or [] if re.search(r"makan di tempat|dine-?in", l or "", re.I)), None)
    if not label:
        return "Tidak diketahui"
    return "Tidak" if re.search(r"\b(tidak|bukan|tanpa)\b", label, re.I) else "Ya"


def buat_kueri(kata, kecamatan="", kabupaten="", desa="") -> str:
    """'kafe Desa Tegalrejo Kecamatan Ceper Klaten'. Tanpa kata 'di': Maps bisa menafsirkannya sebagai rute."""
    kec, des, kab = (kecamatan or "").strip(), (desa or "").strip(), (kabupaten or "").strip()
    bagian = [
        kata,
        des and (des if re.match(r"(desa|kel)", des, re.I) else f"Desa {des}"),
        kec and (kec if re.match(r"kec", kec, re.I) else f"Kecamatan {kec}"),
        kab,
    ]
    return " ".join(b for b in bagian if b)


def url_cari(kueri: str, lokasi=None, radius_km=None) -> str:
    """Dengan lokasi, peta dipusatkan ke titik itu dengan zoom sesuai radius."""
    from urllib.parse import quote

    posisi = f"/@{lokasi[0]},{lokasi[1]},{zoom_untuk_radius(radius_km, lokasi[0])}z" if lokasi else ""
    return f"https://www.google.com/maps/search/{quote(kueri)}{posisi}?hl=id"


def slug(teks) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(teks).lower()).strip("-")


def nama_hasil(desa="", kecamatan="", kabupaten="", lokasi=None, radius_km=None) -> str:
    """Nama folder/file hasil: 'kafe-ceper-klaten', 'kafe-sekitar-3km'."""
    sekitar = f"sekitar-{radius_km:g}km" if lokasi else ""
    bagian = [slug(x) for x in ("kafe", desa, kecamatan, kabupaten, sekitar) if x]
    return "-".join(b for b in bagian if b) or "hasil"
