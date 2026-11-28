"""Inti perhitungan fuzzy Tsukamoto untuk rekomendasi kafe (Jangkar Coffee)."""
import math


def clamp(x):
    return max(0.0, min(1.0, x))


def haversine(lat1, lng1, lat2, lng2):
    """Jarak dua titik di bumi dalam km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


BATAS_MURAH = 0.80  # murah penuh bila harga <= 80% rata-rata (20% di bawah rata-rata)
BATAS_MAHAL = 1.10  # mahal penuh bila harga >= 110% rata-rata (10% di atas rata-rata)


def batas_harga(rata):
    """Titik-titik himpunan harga untuk rata-rata harga Americano wilayah: (murah penuh, rata-rata, mahal penuh)."""
    return BATAS_MURAH * rata, rata, BATAS_MAHAL * rata


def keanggotaan_harga_pas(harga, rata):
    """Derajat (murah, sedang, mahal) untuk harga Americano pas (satu angka), relatif terhadap rata-rata wilayah.

    Murah: 1 sampai 80% rata-rata, turun linier ke 0 tepat di rata-rata.
    Mahal: 0 sampai rata-rata, naik linier ke 1 di 110% rata-rata.
    Sedang = 1 - murah - mahal (segitiga dengan puncak di rata-rata).
    """
    murah_penuh, tengah, mahal_penuh = batas_harga(rata)
    murah = clamp((tengah - harga) / (tengah - murah_penuh))
    mahal = clamp((harga - tengah) / (mahal_penuh - tengah))
    return murah, max(0.0, 1 - murah - mahal), mahal


def label_rupiah(harga):
    return "Rp " + f"{int(round(harga)):,}".replace(",", ".")


def keanggotaan_harga(hmin, hmax):
    """(Cara lama, tidak dipakai lagi oleh rekomendasi.) Keanggotaan untuk rentang harga per orang Maps [hmin, hmax].

    Murah: 1 sampai Rp 20.000, turun linier ke 0 di Rp 35.000.
    Mahal: 0 sampai Rp 50.000, naik linier ke 1 di Rp 70.000.
    Sedang = 1 - murah - mahal. Nilai akhir = rata-rata keanggotaan di sepanjang rentang harga.
    Harga kosong dianggap Rp 25-50 rb. Rp 1 (batas bawah kategori termurah) dianggap 0.
    """
    if hmin is None or hmax is None or hmin != hmin or hmax != hmax:
        hmin, hmax = 25000, 50000
    hmin = 0 if hmin <= 1 else hmin
    n = 2001
    xs = [hmin + (hmax - hmin) * i / (n - 1) for i in range(n)]
    murah = sum(clamp((35000 - x) / 15000) for x in xs) / n
    mahal = sum(clamp((x - 50000) / 20000) for x in xs) / n
    return murah, max(0.0, 1 - murah - mahal), mahal


def label_harga(hmin, hmax):
    if hmin is None or hmax is None or hmin != hmin or hmax != hmax:
        return "Rp 25–50 rb (estimasi)"
    hmin = 0 if hmin <= 1 else hmin
    if hmin == hmax:
        return f"Rp {hmax / 1000:g} rb+"
    return f"Rp {hmin / 1000:g}–{hmax / 1000:g} rb" if hmin else f"Rp 1–{hmax / 1000:g} rb"


JARAK_MAKS_KM = 10  # dekat habis dan jauh penuh pada jarak ini
RATING_BAWAH = 4.2  # rating rendah penuh pada nilai ini atau di bawahnya
RATING_ATAS = 5.0  # rating tinggi penuh pada nilai ini

NAMA_HIMPUNAN = {
    "dekat": "dekat",
    "jauh": "jauh",
    "rating_tinggi": "rating tinggi",
    "rating_rendah": "rating rendah",
    "cocok": "harga cocok",
    "tidak_cocok": "harga tidak cocok",
}

# (operator, premis, konsekuen). Dipakai oleh perhitungan dan penjelasannya.
ATURAN = (
    ("AND", ("dekat", "rating_tinggi"), "tinggi"),
    ("OR", ("jauh", "rating_rendah"), "rendah"),
    ("AND", ("dekat", "cocok"), "tinggi"),
    ("OR", ("jauh", "tidak_cocok"), "rendah"),
    ("AND", ("rating_tinggi", "cocok"), "tinggi"),
    ("OR", ("rating_rendah", "tidak_cocok"), "rendah"),
)


def _teks_aturan(nomor, operator, premis, konsekuen):
    kondisi = f" {operator} ".join(NAMA_HIMPUNAN[p] for p in premis)
    return f"R{nomor}: IF {kondisi} THEN skor {konsekuen}"


RULES = [_teks_aturan(i, *aturan) for i, aturan in enumerate(ATURAN, start=1)]


def harga_cocok(mu_mahal, hemat):
    """Derajat harga cocok. Mode Hemat: tidak mahal (1 - mahal). Mode Bebas: semua harga cocok."""
    return 1 - mu_mahal if hemat else 1.0


def fuzzifikasi(jarak_km, rating):
    """Derajat keanggotaan jarak (dekat/jauh) dan rating (tinggi/rendah)."""
    rentang_rating = RATING_ATAS - RATING_BAWAH
    return {
        "dekat": clamp((JARAK_MAKS_KM - jarak_km) / JARAK_MAKS_KM),
        "jauh": clamp(jarak_km / JARAK_MAKS_KM),
        "rating_tinggi": clamp((rating - RATING_BAWAH) / rentang_rating),
        "rating_rendah": clamp((RATING_ATAS - rating) / rentang_rating),
    }


def derajat(jarak_km, rating, mu_mahal, hemat=True):
    """Semua derajat yang dipakai aturan (kunci seperti NAMA_HIMPUNAN)."""
    cocok = harga_cocok(mu_mahal, hemat)
    return {**fuzzifikasi(jarak_km, rating), "cocok": cocok, "tidak_cocok": 1 - cocok}


def tsukamoto_tempat(jarak_km, rating, mu_mahal, hemat=True):
    """(z akhir 0-100, [(alpha, z) tiap aturan, urut seperti RULES])."""
    # 1) Fuzzifikasi
    mu = derajat(jarak_km, rating, mu_mahal, hemat)
    # 2) Inferensi. Aturan berpasangan: "tinggi" memakai AND = MIN, lawannya "rendah" memakai OR = MAX.
    # Karena alpha tiap pasangan berjumlah 1, skor tidak turun saat salah satu kriteria membaik.
    zs = []
    for operator, premis, konsekuen in ATURAN:
        a = (min if operator == "AND" else max)(mu[p] for p in premis)
        # Konsekuen monoton: Tinggi -> z = 100*a ; Rendah -> z = 100*(1-a)
        zs.append((a, 100 * a if konsekuen == "tinggi" else 100 * (1 - a)))
    # 3) Defuzzifikasi: rata-rata terbobot
    den = sum(a for a, _ in zs)
    z = sum(a * zi for a, zi in zs) / den if den else 0.0
    return z, zs
