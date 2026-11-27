"""Scraper kafe Google Maps untuk SPK. Jalankan dari folder backend/:

    python -m scraper login                                   login Google sekali di profil Chrome scraper
    python -m scraper cari --kecamatan Ceper --kabupaten Klaten [--desa X] [--maks 5] [--semua]
                           [--pembaca ocr|gemini] [--tanpa-harga] [--tanpa-menu]
    python -m scraper cari --lat -7.78 --lng 110.37 --radius 3
    python -m scraper isi-harga [kafe-ceper-klaten] [--maks 30]  harga menu yang belum terbaca (tanpa nama = data induk)
    python -m scraper periksa [--tanpa-foto] [--maks-foto N]   cek ulang foto kafe, foto menu, harga di data induk
    python -m scraper gabung [--dari D:\\maps-place-scrape\\maps-place-scrape\\hasil]

Tiap pencarian disimpan di data/hasil/<nama>/ lalu otomatis digabung ke data induk data/kafe.xlsx (+ data/foto/),
yang dibaca SPK. Menu Scraping di web memakai fungsi yang sama (lihat tugas.py).
"""
import argparse
import subprocess
import sys
from pathlib import Path

from .pengaturan import PROFIL


def _cetak(teks):
    print(teks, flush=True)


def perintah_cari(a):
    from .tugas import cari

    lokasi = (a.lat, a.lng) if a.lat is not None and a.lng is not None else None
    try:
        cari(a.desa, a.kecamatan, a.kabupaten, lokasi, a.radius, a.maks, not a.semua, not a.tanpa_menu,
             None if a.tanpa_harga else a.pembaca, lapor=_cetak)
    except ValueError as e:
        sys.exit(str(e))


def perintah_isi_harga(a):
    from .tugas import isi_harga

    isi_harga(a.nama, a.maks, lapor=_cetak, baca_harga=a.pembaca)


def perintah_gabung(a):
    from .tugas import gabung

    gabung(a.dari, lapor=_cetak)


def perintah_periksa(a):
    from .periksa import periksa

    periksa(ambil_foto=not a.tanpa_foto, maks_foto=a.maks_foto, lapor=_cetak)


def perintah_login(_a):
    """Buka Chrome biasa (tanpa otomatisasi) di halaman login Google memakai profil scraper. Kata sandi diketik sendiri."""
    import os

    kandidat = [
        Path(os.environ.get(v, "")) / "Google" / "Chrome" / "Application" / "chrome.exe"
        for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
    ]
    chrome = next((p for p in kandidat if p.is_file()), None)
    if not chrome:
        sys.exit("Chrome tidak ditemukan. Pasang Google Chrome dulu.")
    PROFIL.mkdir(parents=True, exist_ok=True)
    subprocess.Popen([str(chrome), f"--user-data-dir={PROFIL}", "--no-first-run", "--no-default-browser-check",
                      "https://accounts.google.com/"])
    _cetak("Chrome terbuka. Login ke Google (disarankan akun khusus), lalu TUTUP jendela itu sebelum menjalankan scraper.")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m scraper", description="Scraper kafe Google Maps untuk SPK Jangkar Coffee.")
    sub = p.add_subparsers(dest="perintah", required=True)

    c = sub.add_parser("cari", help="cari kafe di wilayah atau sekitar lokasi")
    c.add_argument("--desa", default="")
    c.add_argument("--kecamatan", default="")
    c.add_argument("--kabupaten", default="")
    c.add_argument("--lat", type=float)
    c.add_argument("--lng", type=float)
    c.add_argument("--radius", type=float, default=3.0, help="jarak jangkauan dari lokasi, km (bawaan 3)")
    c.add_argument("--maks", type=int, help="batas tempat per kata kunci (kosong = semua)")
    c.add_argument("--semua", action="store_true", help="jangan buang tempat di luar kecamatan/kabupaten")
    c.add_argument("--tanpa-harga", action="store_true", help="jangan baca harga dari foto menu")
    c.add_argument("--tanpa-menu", action="store_true", help="jangan unduh foto menu (lebih cepat)")
    c.add_argument("--pembaca", choices=["ocr", "gemini"], default="ocr",
                   help="pembaca harga dari foto menu: ocr (lokal, tanpa kuota; bawaan) atau gemini")
    c.set_defaults(fungsi=perintah_cari)

    h = sub.add_parser("isi-harga", help="lanjutkan pembacaan harga menu untuk hasil yang sudah ada")
    h.add_argument("nama", nargs="?", help="nama folder di data/hasil (kosong = semua kafe di data induk)")
    h.add_argument("--maks", type=int)
    h.add_argument("--pembaca", choices=["ocr", "gemini"], default="ocr")
    h.set_defaults(fungsi=perintah_isi_harga)

    g = sub.add_parser("gabung", help="gabungkan semua hasil ke data induk data/kafe.xlsx")
    g.add_argument("--dari", action="append", default=[], help="folder hasil tambahan, mis. hasil scraper Node lama")
    g.set_defaults(fungsi=perintah_gabung)

    k = sub.add_parser("periksa", help="periksa ulang foto kafe, foto menu, harga Americano/Latte di data induk")
    k.add_argument("--tanpa-foto", action="store_true", help="jangan ambil foto kafe yang hilang dari Google Maps")
    k.add_argument("--maks-foto", type=int, help="batas kafe yang diambil foto utamanya sekali jalan")
    k.set_defaults(fungsi=perintah_periksa)

    sub.add_parser("login", help="login Google di profil Chrome scraper").set_defaults(fungsi=perintah_login)

    a = p.parse_args(argv)
    a.fungsi(a)


if __name__ == "__main__":
    main()
