"""Penjelasan langkah demi langkah satu perhitungan Tsukamoto: rumus berisi angka, titik grafik, dan hasil.

Semua nilai berasal dari fungsi di fuzzy_core.py; modul ini hanya menyusunnya untuk ditampilkan. Tanpa pandas.
"""
import math

from fuzzy_core import (
    ATURAN, JARAK_MAKS_KM, NAMA_HIMPUNAN, RATING_ATAS, RATING_BAWAH, RULES, batas_harga, derajat, fuzzifikasi,
    keanggotaan_harga_pas, tsukamoto_tempat,
)


def angka(x, desimal=3):
    """Angka gaya Indonesia: koma desimal dan tanda minus yang jelas."""
    teks = f"{x:.{desimal}f}"
    if float(teks) == 0:
        teks = teks.lstrip("-")
    return teks.replace(".", ",").replace("-", "−")


def ribuan(x):
    return f"{int(round(x)):,}".replace(",", ".")


def _rumus(ekspresi, mentah, nilai):
    """"ekspresi = hasil", ditambah keterangan bila hasilnya di luar 0-1 sehingga dibatasi."""
    teks = f"{ekspresi} = {angka(mentah)}"
    if abs(mentah - nilai) > 1e-9:
        teks += f" → dibatasi menjadi {angka(nilai)}"
    return teks


def _himpunan(kunci, nama, nilai, rumus, titik, fungsi):
    """Satu himpunan fuzzy: derajatnya, rumusnya, dan titik-titik patah garisnya untuk digambar."""
    return {"kunci": kunci, "nama": nama, "nilai": nilai, "rumus": rumus, "kurva": [[x, fungsi(x)] for x in titik]}


def _variabel_jarak(d):
    f = fuzzifikasi(d, RATING_ATAS)
    titik = [0, JARAK_MAKS_KM, max(JARAK_MAKS_KM + 2, math.ceil(d))]
    m = JARAK_MAKS_KM
    return {
        "kunci": "jarak", "nama": "Jarak", "nilai": d, "domain": [titik[0], titik[-1]], "titik": titik,
        "himpunan": [
            _himpunan("dekat", "Dekat", f["dekat"], _rumus(f"({m} − {angka(d)}) / {m}", (m - d) / m, f["dekat"]),
                      titik, lambda x: fuzzifikasi(x, RATING_ATAS)["dekat"]),
            _himpunan("jauh", "Jauh", f["jauh"], _rumus(f"{angka(d)} / {m}", d / m, f["jauh"]),
                      titik, lambda x: fuzzifikasi(x, RATING_ATAS)["jauh"]),
        ],
    }


def _variabel_rating(r):
    f = fuzzifikasi(0, r)
    titik = [min(3.5, r), RATING_BAWAH, RATING_ATAS]
    bawah, atas = angka(RATING_BAWAH, 1), angka(RATING_ATAS, 1)
    rentang = RATING_ATAS - RATING_BAWAH
    lebar = angka(rentang, 1)
    return {
        "kunci": "rating", "nama": "Rating", "nilai": r, "domain": [titik[0], titik[-1]], "titik": titik,
        "himpunan": [
            _himpunan("rating_tinggi", "Tinggi", f["rating_tinggi"],
                      _rumus(f"({angka(r, 1)} − {bawah}) / {lebar}", (r - RATING_BAWAH) / rentang, f["rating_tinggi"]),
                      titik, lambda x: fuzzifikasi(0, x)["rating_tinggi"]),
            _himpunan("rating_rendah", "Rendah", f["rating_rendah"],
                      _rumus(f"({atas} − {angka(r, 1)}) / {lebar}", (RATING_ATAS - r) / rentang, f["rating_rendah"]),
                      titik, lambda x: fuzzifikasi(0, x)["rating_rendah"]),
        ],
    }


def _variabel_harga(h, rata):
    murah_penuh, tengah, mahal_penuh = batas_harga(rata)
    murah, sedang, mahal = keanggotaan_harga_pas(h, rata)
    titik = [min(0.5 * rata, h), murah_penuh, tengah, mahal_penuh, max(1.5 * rata, h)]
    return {
        "kunci": "harga", "nama": "Harga Americano", "nilai": h, "domain": [titik[0], titik[-1]], "titik": titik,
        "himpunan": [
            _himpunan("murah", "Murah", murah,
                      _rumus(f"({ribuan(tengah)} − {ribuan(h)}) / ({ribuan(tengah)} − {ribuan(murah_penuh)})",
                             (tengah - h) / (tengah - murah_penuh), murah),
                      titik, lambda x: keanggotaan_harga_pas(x, rata)[0]),
            _himpunan("sedang", "Sedang", sedang, f"1 − {angka(murah)} − {angka(mahal)} = {angka(sedang)}",
                      titik, lambda x: keanggotaan_harga_pas(x, rata)[1]),
            _himpunan("mahal", "Mahal", mahal,
                      _rumus(f"({ribuan(h)} − {ribuan(tengah)}) / ({ribuan(mahal_penuh)} − {ribuan(tengah)})",
                             (h - tengah) / (mahal_penuh - tengah), mahal),
                      titik, lambda x: keanggotaan_harga_pas(x, rata)[2]),
        ],
    }


def jelaskan(jarak_km, rating, harga, rata, hemat=True) -> dict:
    """Seluruh tahap Tsukamoto untuk satu masukan. `rata` = rata-rata harga Americano wilayah."""
    mahal = keanggotaan_harga_pas(harga, rata)[2]
    mu = derajat(jarak_km, rating, mahal, hemat)
    z_akhir, zs = tsukamoto_tempat(jarak_km, rating, mahal, hemat)
    murah_penuh, _, mahal_penuh = batas_harga(rata)

    if hemat:
        rumus_cocok = f"1 − mahal = 1 − {angka(mahal)} = {angka(mu['cocok'])}"
    else:
        rumus_cocok = f"Mode Bebas: semua harga cocok = {angka(mu['cocok'])}"

    aturan = []
    for teks, (operator, premis, konsekuen), (a, z) in zip(RULES, ATURAN, zs):
        fungsi = "min" if operator == "AND" else "max"
        isi = "; ".join(angka(mu[p]) for p in premis)
        pengali = angka(a) if konsekuen == "tinggi" else f"(1 − {angka(a)})"
        kode, kalimat = teks.split(": ", 1)
        aturan.append({
            "kode": kode, "teks": kalimat, "operator": operator, "konsekuen": konsekuen,
            "premis": [{"nama": NAMA_HIMPUNAN[p], "nilai": mu[p]} for p in premis],
            "alpha": a, "rumus_alpha": f"{fungsi}({isi}) = {angka(a)}",
            "z": z, "rumus_z": f"100 × {pengali} = {angka(z, 2)}",
            "alpha_z": a * z,
        })

    jumlah_alpha_z = sum(r["alpha_z"] for r in aturan)
    jumlah_alpha = sum(r["alpha"] for r in aturan)
    # Tiap pasangan menyumbang alpha*z = 100*alpha(aturan tinggi) dengan jumlah alpha 1 (METODE.md bagian 6).
    tinggi = [r for r in aturan if r["konsekuen"] == "tinggi"]
    return {
        "masukan": {
            "jarak_km": jarak_km, "rating": rating, "harga": harga, "rata_rata": rata,
            "murah_penuh": murah_penuh, "mahal_penuh": mahal_penuh, "hemat": hemat,
        },
        "variabel": [_variabel_jarak(jarak_km), _variabel_rating(rating), _variabel_harga(harga, rata)],
        "harga_cocok": {
            "nilai": mu["cocok"], "rumus": rumus_cocok,
            "tidak_cocok": mu["tidak_cocok"],
            "rumus_tidak_cocok": f"1 − cocok = 1 − {angka(mu['cocok'])} = {angka(mu['tidak_cocok'])}",
        },
        "aturan": aturan,
        "defuzzifikasi": {
            "jumlah_alpha_z": jumlah_alpha_z,
            "jumlah_alpha": jumlah_alpha,
            "z": z_akhir,
            "pembilang": " + ".join(f"({angka(r['alpha'])} × {angka(r['z'], 2)})" for r in aturan),
            "penyebut": " + ".join(angka(r["alpha"]) for r in aturan),
            "rumus": f"{angka(jumlah_alpha_z, 2)} / {angka(jumlah_alpha)} = {angka(z_akhir, 2)}",
            "ringkas": "100 × (" + " + ".join(angka(r["alpha"]) for r in tinggi) + f") / {len(tinggi)} = {angka(z_akhir, 2)}",
        },
    }
